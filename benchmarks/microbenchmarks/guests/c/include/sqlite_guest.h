#ifndef SQLITE_GUEST_H
#define SQLITE_GUEST_H

#include "sqlite_config.h"

#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Weverything"
#include "sqlite3.c"
#pragma clang diagnostic pop

static int vfs_open(sqlite3_vfs *vfs, const char *name, sqlite3_file *file,
                    int flags, int *out_flags) {
  (void)vfs, (void)name, (void)flags, (void)out_flags;
  file->pMethods = 0;
  return SQLITE_CANTOPEN;
}

static int vfs_delete(sqlite3_vfs *vfs, const char *name, int sync_dir) {
  (void)vfs, (void)name, (void)sync_dir;
  return SQLITE_IOERR_DELETE;
}

static int vfs_access(sqlite3_vfs *vfs, const char *name, int flags, int *out) {
  (void)vfs, (void)name, (void)flags;
  *out = 0;
  return SQLITE_OK;
}

static int vfs_full_pathname(sqlite3_vfs *vfs, const char *name, int n,
                             char *out) {
  (void)vfs;
  sqlite3_snprintf(n, out, "%s", name);
  return SQLITE_OK;
}

static int vfs_randomness(sqlite3_vfs *vfs, int n, char *out) {
  (void)vfs;
  uint64_t x = 0x2545f4914f6cdd1dULL;
  for (int i = 0; i < n; i++) {
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    out[i] = (char)(x >> 56);
  }
  return n;
}

static int vfs_sleep(sqlite3_vfs *vfs, int micros) {
  (void)vfs;
  return micros;
}

#define FIXED_TIME_MS 212602449600000LL

static int vfs_current_time_int64(sqlite3_vfs *vfs, sqlite3_int64 *out) {
  (void)vfs;
  *out = FIXED_TIME_MS;
  return SQLITE_OK;
}

static int vfs_current_time(sqlite3_vfs *vfs, double *out) {
  (void)vfs;
  *out = FIXED_TIME_MS / 86400000.0;
  return SQLITE_OK;
}

static int vfs_get_last_error(sqlite3_vfs *vfs, int n, char *out) {
  (void)vfs, (void)n, (void)out;
  return 0;
}

static sqlite3_vfs guest_vfs = {
    .iVersion = 2,
    .szOsFile = sizeof(sqlite3_file),
    .mxPathname = 512,
    .zName = "guest",
    .xOpen = vfs_open,
    .xDelete = vfs_delete,
    .xAccess = vfs_access,
    .xFullPathname = vfs_full_pathname,
    .xRandomness = vfs_randomness,
    .xSleep = vfs_sleep,
    .xCurrentTime = vfs_current_time,
    .xGetLastError = vfs_get_last_error,
    .xCurrentTimeInt64 = vfs_current_time_int64,
};

int sqlite3_os_init(void) { return sqlite3_vfs_register(&guest_vfs, 1); }

int sqlite3_os_end(void) { return SQLITE_OK; }

int32_t __imported_wasi_snapshot_preview1_fd_write(int32_t fd, int32_t iovs,
                                                   int32_t len, int32_t out) {
  (void)fd, (void)iovs, (void)len, (void)out;
  fail();
}

int32_t __imported_wasi_snapshot_preview1_environ_get(int32_t a, int32_t b) {
  (void)a, (void)b;
  fail();
}

int32_t __imported_wasi_snapshot_preview1_environ_sizes_get(int32_t a,
                                                            int32_t b) {
  (void)a, (void)b;
  fail();
}

_Noreturn void __imported_wasi_snapshot_preview1_proc_exit(int32_t code) {
  (void)code;
  fail();
}

#endif
