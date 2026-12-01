#ifndef SPEEDTEST1_GUEST_H
#define SPEEDTEST1_GUEST_H

#ifndef SPEEDTEST1_TESTSET
#error "define SPEEDTEST1_TESTSET before including speedtest1_guest.h"
#endif

#include "sqlite_config.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

#include "sqlite3.h"

static uint64_t run_hash;

static void hash_bytes(const void *data, size_t n) {
  const unsigned char *p = data;
  run_hash = fold(run_hash, n);
  for (size_t k = 0; k < n; k += 8) {
    uint64_t word = 0;
    memcpy(&word, p + k, n - k < 8 ? n - k : 8);
    run_hash = fold(run_hash, word);
  }
}

static int guest_vfprintf(FILE *f, const char *format, va_list ap) {
  (void)f;
  char *s = sqlite3_vmprintf(format, ap);
  if (!s)
    fail();
  int n = (int)strlen(s);
  hash_bytes(s, (size_t)n);
  sqlite3_free(s);
  return n;
}

static int guest_fprintf(FILE *f, const char *format, ...) {
  va_list ap;
  va_start(ap, format);
  int n = guest_vfprintf(f, format, ap);
  va_end(ap);
  return n;
}

static int guest_printf(const char *format, ...) {
  va_list ap;
  va_start(ap, format);
  int n = guest_vfprintf(0, format, ap);
  va_end(ap);
  return n;
}

__attribute__((noreturn)) static void guest_exit(int code) {
  (void)code;
  fail();
}

_Noreturn void __assert_fail(const char *expr, const char *file, int line,
                             const char *func) {
  (void)expr, (void)file, (void)line, (void)func;
  fail();
}

static const unsigned char *guest_column_text(sqlite3_stmt *stmt, int i) {
  int type = sqlite3_column_type(stmt, i);
  run_hash = fold(run_hash, (uint64_t)type);
  if (type == SQLITE_FLOAT) {
    double value = sqlite3_column_double(stmt, i);
    uint64_t bits;
    memcpy(&bits, &value, sizeof bits);
    run_hash = fold(run_hash, bits);
  }
  const unsigned char *text = sqlite3_column_text(stmt, i);
  if (text)
    hash_bytes(text, (size_t)sqlite3_column_bytes(stmt, i));
  return text;
}

#undef stdout
#undef stderr
#define stdout ((FILE *)1)
#define stderr ((FILE *)2)
#define printf guest_printf
#define fprintf guest_fprintf
#define vfprintf guest_vfprintf
#define fflush(f) ((void)(f), 0)
#define fopen(path, mode) ((void)(path), (void)(mode), (FILE *)0)
#define fclose(f) ((void)(f), 0)
#define fwrite(p, size, n, f) ((void)(p), (void)(size), (void)(f), (n))
#define unlink(path) ((void)(path), 0)
#define exit guest_exit
#define sqlite3_column_text guest_column_text
#define main speedtest1_main

#define SQLITE_SPEEDTEST1_WASM 1
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Weverything"
#include "../../../../../deps/sqlite/test/speedtest1.c"
#pragma clang diagnostic pop

#undef main
#undef exit

static uint64_t size;

static uint64_t run_once(void) {
  char size_arg[24];
  char testset[] = SPEEDTEST1_TESTSET;
  sqlite3_snprintf(sizeof size_arg, size_arg, "%llu", (unsigned long long)size);
  char *argv[] = {"speedtest1", "--memdb",   "--verify", "--size",
                  size_arg,     "--testset", testset,    0};
  sqlite3_randomness(0, 0);
  run_hash = 0;
  if (speedtest1_main(7, argv) != 0)
    fail();
  return run_hash;
}

__attribute__((export_name("bench_setup"))) void bench_setup(uint64_t param) {
  if (param == 0 || param > 1000000)
    fail();
  size = param;
  run_once();
}

__attribute__((export_name("bench_run"))) uint64_t bench_run(uint64_t iters) {
  uint64_t acc = 0;
  for (uint64_t k = 0; k < iters; k++)
    acc = fold(acc, run_once());
  return acc;
}

#endif
