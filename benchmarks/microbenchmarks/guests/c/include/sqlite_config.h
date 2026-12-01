#ifndef SQLITE_CONFIG_H
#define SQLITE_CONFIG_H

#define SQLITE_OS_OTHER 1
#define SQLITE_THREADSAFE 0
#define SQLITE_TEMP_STORE 3
#define SQLITE_DEFAULT_MEMSTATUS 0
#define SQLITE_OMIT_LOAD_EXTENSION 1
#define SQLITE_OMIT_LOCALTIME 1
#define SQLITE_OMIT_WAL 1
#define SQLITE_OMIT_SHARED_CACHE 1
#define SQLITE_OMIT_DEPRECATED 1

#include <stdint.h>

__attribute__((noreturn, cold)) static inline void fail(void) {
  __builtin_trap();
}

static inline uint64_t fold(uint64_t acc, uint64_t value) {
  return (((acc << 7) | (acc >> 57)) ^ value) + 0x9e3779b97f4a7c15ULL;
}

#endif
