use std::{
    future::Future,
    pin::pin,
    ptr,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    task::{Context, Poll, Waker},
};

use anyhow::Result;
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha8Rng;
use wasmtime::{AsContext, AsContextMut, Memory};

#[derive(Clone, Debug)]
pub(crate) struct FaultConfig {
    pub(crate) targets: Vec<FaultTarget>,
    pub(crate) seed: u64,
    pub(crate) period_fuel: u64,
    pub(crate) max_flips: Option<u64>,
}

impl FaultConfig {
    pub(crate) fn new(
        targets: Vec<FaultTarget>,
        seed: u64,
        period_fuel: u64,
        max_flips: Option<u64>,
    ) -> Self {
        Self {
            targets,
            seed,
            period_fuel,
            max_flips,
        }
    }

    pub(crate) fn target_list(&self) -> String {
        self.targets
            .iter()
            .map(|target| target.name())
            .collect::<Vec<_>>()
            .join(",")
    }

    pub(crate) fn uses_encoded_shadow(&self) -> bool {
        self.targets.contains(&FaultTarget::EncodedShadow)
    }

    pub(crate) fn can_leave_memory_mismatch(&self) -> bool {
        self.targets.contains(&FaultTarget::LinearMemory)
            || self.targets.contains(&FaultTarget::EncodedShadow)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum FaultTarget {
    LinearMemory,
    EncodedShadow,
    GuestStack,
    Code,
}

impl FaultTarget {
    fn name(self) -> &'static str {
        match self {
            FaultTarget::LinearMemory => "memory",
            FaultTarget::EncodedShadow => "shadow",
            FaultTarget::GuestStack => "stack",
            FaultTarget::Code => "code",
        }
    }
}

#[derive(Default)]
pub(crate) struct FaultRegions {
    memory: FaultRegion,
    shadow: FaultRegion,
    stack: FaultRegion,
    code: FaultRegion,
}

impl FaultRegions {
    fn region(&self, target: FaultTarget) -> &FaultRegion {
        match target {
            FaultTarget::LinearMemory => &self.memory,
            FaultTarget::EncodedShadow => &self.shadow,
            FaultTarget::GuestStack => &self.stack,
            FaultTarget::Code => &self.code,
        }
    }

    pub(crate) fn refresh(&self, mut store: impl AsContextMut, memory: Memory, text: &[u8]) {
        let store = &mut store.as_context_mut();
        self.memory
            .set(memory.data_ptr(&*store) as usize, memory.data_size(&*store));
        self.code.set(text.as_ptr() as usize, text.len());
        match memory.an_shadow_data_mut_for_test(&mut *store) {
            Some(shadow) => self.shadow.set(shadow.as_mut_ptr() as usize, shadow.len()),
            None => self.shadow.clear(),
        }
        match store.as_context().wasm_stack_raw_parts_for_test() {
            Some((base, len)) => self.stack.set(base as usize, len),
            None => self.stack.clear(),
        }
    }

    pub(crate) fn clear_stack(&self) {
        self.stack.clear();
    }
}

#[derive(Default)]
struct FaultRegion {
    base: AtomicUsize,
    len: AtomicUsize,
}

impl FaultRegion {
    fn set(&self, base: usize, len: usize) {
        self.base.store(base, Ordering::Relaxed);
        self.len.store(len, Ordering::Relaxed);
    }

    fn clear(&self) {
        self.set(0, 0);
    }

    fn get(&self) -> Option<(usize, usize)> {
        let base = self.base.load(Ordering::Relaxed);
        let len = self.len.load(Ordering::Relaxed);
        (base != 0 && len != 0).then_some((base, len))
    }

    fn active(&self) -> bool {
        let base = self.base.load(Ordering::Relaxed);
        let len = self.len.load(Ordering::Relaxed);
        base != 0 && len != 0
    }
}

#[derive(Default)]
pub(crate) struct FaultStats {
    pub(crate) flips: u64,
    pub(crate) skipped: u64,
}

pub(crate) struct FaultInjector {
    config: FaultConfig,
    regions: Arc<FaultRegions>,
    rng: ChaCha8Rng,
    pub(crate) stats: FaultStats,
}

impl FaultInjector {
    pub(crate) fn new(config: FaultConfig, regions: Arc<FaultRegions>) -> Self {
        Self {
            rng: ChaCha8Rng::seed_from_u64(config.seed),
            config,
            regions,
            stats: FaultStats::default(),
        }
    }

    fn tick(&mut self) {
        if self
            .config
            .max_flips
            .is_some_and(|max| self.stats.flips >= max)
        {
            return;
        }
        let available: Vec<&FaultTarget> = self
            .config
            .targets
            .iter()
            .filter(|target| self.regions.region(**target).active())
            .collect();
        // let available: Vec<(usize, usize)> = self
        //     .config
        //     .targets
        //     .iter()
        //     .filter_map(|target| self.regions.region(*target).get())
        //     .collect();
        if available.is_empty() {
            self.stats.skipped += 1;
            return;
        }
        // let (base, len) = available[self.rng.gen_range(0..available.len())];
        let selected = available[self.rng.gen_range(0..available.len())];
        dbg!(selected.name());
        let (base, len) = self
            .regions
            .region(*selected)
            .get()
            .expect("region must be active");
        let ptr = base.wrapping_add(self.rng.gen_range(0..len)) as *mut u8;
        let bit = 1u8 << self.rng.gen_range(0..8);
        if matches!(selected, FaultTarget::Code) {
            unsafe {
                flip_code(ptr as usize, bit).unwrap();
            }
        } else {
            unsafe {
                let old = ptr::read_volatile(ptr);
                ptr::write_volatile(ptr, old ^ bit);
            }
        }
        self.stats.flips += 1;
    }

    pub(crate) fn run<F: Future>(&mut self, future: F) -> F::Output {
        let mut future = pin!(future);
        let mut cx = Context::from_waker(Waker::noop());
        loop {
            match future.as_mut().poll(&mut cx) {
                Poll::Ready(output) => return output,
                Poll::Pending => self.tick(),
            }
        }
    }
}

pub(crate) fn parse_fault_targets(raw: &str) -> Result<Vec<FaultTarget>> {
    let mut targets = Vec::new();
    for item in raw.split(',') {
        let item = item.trim().to_ascii_lowercase();
        match item.as_str() {
            "all" => {
                push_fault_target(&mut targets, FaultTarget::LinearMemory);
                push_fault_target(&mut targets, FaultTarget::EncodedShadow);
                push_fault_target(&mut targets, FaultTarget::GuestStack);
                push_fault_target(&mut targets, FaultTarget::Code);
            }
            "mem" | "memory" | "linear" | "linear-memory" => {
                push_fault_target(&mut targets, FaultTarget::LinearMemory);
            }
            "shadow" | "encoded-shadow" | "an-shadow" => {
                push_fault_target(&mut targets, FaultTarget::EncodedShadow);
            }
            "stack" | "guest-stack" | "wasm-stack" => {
                push_fault_target(&mut targets, FaultTarget::GuestStack);
            }
            "code" | "guest-code" => {
                push_fault_target(&mut targets, FaultTarget::Code);
            }
            "" => {}
            other => {
                return Err(anyhow::anyhow!(
                    "unknown fault target {other:?}; use memory, shadow, stack, or all"
                ));
            }
        }
    }
    if targets.is_empty() {
        return Err(anyhow::anyhow!("--fault needs at least one target"));
    }
    Ok(targets)
}

fn push_fault_target(targets: &mut Vec<FaultTarget>, target: FaultTarget) {
    if !targets.contains(&target) {
        targets.push(target);
    }
}

pub(crate) fn parse_u64_arg(flag: &str, raw: String) -> Result<u64> {
    if let Some(hex) = raw.strip_prefix("0x").or_else(|| raw.strip_prefix("0X")) {
        u64::from_str_radix(hex, 16)
            .map_err(|e| anyhow::anyhow!("{flag} has invalid hex value {raw:?}: {e}"))
    } else {
        raw.parse::<u64>()
            .map_err(|e| anyhow::anyhow!("{flag} has invalid value {raw:?}: {e}"))
    }
}

pub unsafe fn flip_data(addr: usize, bit: u8) {
    let ptr = addr as *mut u8;
    unsafe { ptr.write_volatile(ptr.read_volatile() ^ (1 << bit)) };
}

pub unsafe fn flip_code(addr: usize, bit: u8) -> Result<()> {
    let page = unsafe { libc::sysconf(libc::_SC_PAGESIZE) } as usize;
    let base = (addr & !(page - 1)) as *mut libc::c_void;
    if unsafe { libc::mprotect(base, page, libc::PROT_READ | libc::PROT_WRITE) } != 0 {
        panic!("mprotect(RW) failed: {}", std::io::Error::last_os_error());
    }
    unsafe { flip_data(addr, bit) };
    if unsafe { libc::mprotect(base, page, libc::PROT_READ | libc::PROT_EXEC) } != 0 {
        panic!("mprotect(RX) failed: {}", std::io::Error::last_os_error());
    }
    unsafe { flush_icache(addr, 1) };
    Ok(())
}

#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
unsafe fn flush_icache(addr: usize, len: usize) {
    unsafe extern "C" {
        fn sys_icache_invalidate(start: *mut libc::c_void, len: usize);
    }
    unsafe { sys_icache_invalidate(addr as *mut libc::c_void, len) }
}

#[cfg(not(target_arch = "aarch64"))]
unsafe fn flush_icache(_addr: usize, _len: usize) {}
