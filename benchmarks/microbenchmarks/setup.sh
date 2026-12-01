#!/usr/bin/env bash
# Builds micro-host and every guest into build/<name>.wasm:
#   guests/rust/<crate>  -> build/<lib name>.wasm   (wasm32-unknown-unknown)
#   guests/c/<dir>/*.c   -> build/<dir>.wasm         (WASI SDK clang, reactor,
#                                                     soft floats; see below)
# A guests/c/<dir>/cflags file, if present, adds extra compiler flags
# (whitespace-separated) for that guest.
set -euo pipefail
export RUSTUP_TOOLCHAIN="${RUSTUP_TOOLCHAIN:-stable}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WASI_SDK_DIR="${WASI_SDK_DIR:-/opt/wasi-sdk}"
BUILD="$HERE/build"

[[ -f "$ROOT/deps/wasmtime-an/Cargo.toml" ]] || {
  echo "Missing wasmtime-an; run git submodule update --init --recursive first" >&2; exit 1;
}
rustup target list --installed 2>/dev/null | grep -qx wasm32-unknown-unknown || {
  echo "Run rustup target add --toolchain $RUSTUP_TOOLCHAIN wasm32-unknown-unknown first" >&2; exit 1;
}

rm -rf "$BUILD"
mkdir -p "$BUILD"

echo "==> Build micro-host"
cargo build --locked --release --manifest-path "$HERE/host/Cargo.toml"

echo "==> Build Rust guests"
# Not --locked: adding a guest crate changes the lock file (guests have no
# external dependencies, so nothing is resolved from the network).
# Run from guests/rust so cargo picks up guests/rust/.cargo/config.toml.
(cd "$HERE/guests/rust" && cargo build --release --target wasm32-unknown-unknown)
for wasm in "$HERE"/guests/rust/target/wasm32-unknown-unknown/release/*.wasm; do
  [[ -e "$wasm" ]] || continue
  cp "$wasm" "$BUILD/"
  echo "    $(basename "$wasm")"
done

TRANSPILER="$ROOT/deps/wasm-float-transpiler/target/release/wasm-float-transpiler"
SOFT_FLOAT="$ROOT/deps/wasm-float-transpiler/target/wasm32-wasip1/release/libwasm_soft_float_apfloat.a"
SQLITE_AMALG="$BUILD/sqlite-amalg"
SOFT_FLOAT_FLAGS=()

# Every C guest links the soft-float helpers and gets the official SQLite
# amalgamation on the include path; its floats are then replaced by
# wasm-float-transpiler.
prepare_softfloat() {
  [[ ${#SOFT_FLOAT_FLAGS[@]} -gt 0 ]] && return
  [[ -x "$TRANSPILER" && -f "$SOFT_FLOAT" ]] || {
    echo "C guests need the float transpiler; run ../../build-deps.sh first" >&2; exit 1;
  }
  [[ -f "$ROOT/deps/sqlite/configure" ]] || {
    echo "Missing deps/sqlite; run git submodule update --init --recursive first" >&2; exit 1;
  }
  echo "    generating the SQLite amalgamation from deps/sqlite"
  mkdir -p "$SQLITE_AMALG"
  (
    cd "$SQLITE_AMALG"
    "$ROOT/deps/sqlite/configure" --disable-tcl --disable-readline > configure.log 2>&1
    make sqlite3.c sqlite3.h > make.log 2>&1
  ) || { echo "SQLite amalgamation failed; see $SQLITE_AMALG/*.log" >&2; exit 1; }
  # The transpiler adds calls to leaf functions, so the red zone must go.
  SOFT_FLOAT_FLAGS=(-Xclang -disable-red-zone -I "$SQLITE_AMALG" "$SOFT_FLOAT")
  local symbol
  while read -r symbol; do
    SOFT_FLOAT_FLAGS+=("-Wl,--export=$symbol")
  done < <("$WASI_SDK_DIR/bin/llvm-nm" --defined-only "$SOFT_FLOAT" 2>/dev/null \
             | awk '$2 == "T" && $3 ~ /^__wasm_soft_float_/ {print $3}' | sort -u)
}

echo "==> Build C guests"
for dir in "$HERE"/guests/c/*/; do
  name="$(basename "$dir")"
  [[ "$name" == include ]] && continue
  sources=("$dir"*.c)
  [[ -e "${sources[0]}" ]] || continue
  [[ -x "$WASI_SDK_DIR/bin/clang" ]] || {
    echo "C guest $name needs the WASI SDK; set WASI_SDK_DIR (tried $WASI_SDK_DIR)" >&2; exit 1;
  }
  extra=()
  [[ -f "$dir/cflags" ]] && read -r -a extra < "$dir/cflags"
  prepare_softfloat
  out="$BUILD/$name.with-floats.wasm"
  "$WASI_SDK_DIR/bin/clang" --sysroot="$WASI_SDK_DIR/share/wasi-sysroot" \
    --target=wasm32-wasip1 -O3 -mno-simd128 -mexec-model=reactor \
    -Wall -Wextra -I "$HERE/guests/c/include" "${SOFT_FLOAT_FLAGS[@]}" \
    ${extra[@]+"${extra[@]}"} \
    "${sources[@]}" -o "$out"
  "$TRANSPILER" "$out" "$BUILD/$name.wasm"
  rm "$out"
  echo "    $name.wasm"
done
rm -rf "$SQLITE_AMALG"

echo "==> Done. Guests are in build/; register them in benches.conf."
