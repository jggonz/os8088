/*
 * os88libc.c - Freestanding 32-bit C runtime for Duke3D on kern_mega (SPEC.md 144)
 *
 * Provides:
 *   - 2-stack cooperative coroutine switch (os88_coro_swap) & setjmp/longjmp
 *   - Free-list + bump heap allocator with post-cache headroom guard
 *   - Unified POSIX fd + FILE * I/O bridged to os8088 FAT driver via hostcalls
 *   - opendir/readdir/closedir over launch folder (HC_FILE_LIST)
 *   - clock(), time(), localtime(), strtod(), snprintf/vsnprintf/sscanf
 *   - Fast 2-DIVL 64-bit integer division (__divdi3/__udivdi3/__moddi3/__umoddi3)
 */
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>
#include <limits.h>
#include <ctype.h>
#include <errno.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <dirent.h>
#include <time.h>
#include <sys/stat.h>

#include "os88duke.h"

int errno = 0;

/* --- Cooperative coroutine switch & setjmp/longjmp ------------------------- */
static uint32_t os88_jmpbuf[6]; /* ebx, esi, edi, ebp, esp, eip */
int      os88_exit_armed;
int      os88_exit_code;
char     os88_last_err[128];

void __attribute__((naked)) os88_coro_swap(uint32_t *save_esp, uint32_t new_esp)
{
    __asm__ volatile (
        "movl 4(%esp), %eax\n\t"
        "movl 8(%esp), %edx\n\t"
        "pushl %ebx\n\t"
        "pushl %esi\n\t"
        "pushl %edi\n\t"
        "pushl %ebp\n\t"
        "movl %esp, (%eax)\n\t"
        "movl %edx, %esp\n\t"
        "popl %ebp\n\t"
        "popl %edi\n\t"
        "popl %esi\n\t"
        "popl %ebx\n\t"
        "ret\n\t"
    );
}

int __attribute__((naked)) os88_setjmp(uint32_t *buf)
{
    __asm__ volatile (
        "movl 4(%esp), %eax\n\t"
        "movl %ebx, 0(%eax)\n\t"
        "movl %esi, 4(%eax)\n\t"
        "movl %edi, 8(%eax)\n\t"
        "movl %ebp, 12(%eax)\n\t"
        "leal 4(%esp), %ecx\n\t"
        "movl %ecx, 16(%eax)\n\t"
        "movl 0(%esp), %ecx\n\t"
        "movl %ecx, 20(%eax)\n\t"
        "xorl %eax, %eax\n\t"
        "ret\n\t"
    );
}

void __attribute__((naked)) os88_longjmp(uint32_t *buf, int val)
{
    __asm__ volatile (
        "movl 4(%esp), %edx\n\t"
        "movl 8(%esp), %eax\n\t"
        "testl %eax, %eax\n\t"
        "jnz 1f\n\t"
        "movl $1, %eax\n\t"
        "1:\n\t"
        "movl 0(%edx), %ebx\n\t"
        "movl 4(%edx), %esi\n\t"
        "movl 8(%edx), %edi\n\t"
        "movl 12(%edx), %ebp\n\t"
        "movl 16(%edx), %esp\n\t"
        "jmp *20(%edx)\n\t"
    );
}

uint32_t *os88_exit_jmpbuf(void) { return os88_jmpbuf; }

void os88_log(const char *s)
{
    if (!s) return;
    size_t n = strlen(s);
    if (n > 0)
        os88_hostcall(HC_LOG, (uint32_t)(uintptr_t)s, (uint32_t)n, 0);
}

/* --- Heap allocator over flat arena with post-cache headroom --------------- */
typedef struct blk_hdr {
    uint32_t size;          /* usable bytes, multiple of 16 */
    uint32_t magic_free;    /* 0xD00A0001 = used, 0xD00A0000 = free */
    struct blk_hdr *next;
    uint32_t pad;
} blk_hdr_t;

#define BLK_USED 0xD00A0001u
#define BLK_FREE 0xD00A0000u
#define BIG_ALLOC_RESERVE (512u * 1024u)

static uint32_t heap_cur = 0;
static uint32_t heap_lim = 0;
static blk_hdr_t *free_list = NULL;

void os88_libc_init(uint32_t start, uint32_t end)
{
    heap_cur = (start + 15u) & ~15u;
    heap_lim = end & ~15u;
    free_list = NULL;
    os88_last_err[0] = '\0';
}

void *malloc(size_t size)
{
    if (size == 0) size = 16;
    uint32_t need = (uint32_t)((size + 15u) & ~15u);
    if (need < size) return NULL;

    /* First-fit on free list */
    blk_hdr_t **pp = &free_list;
    while (*pp) {
        blk_hdr_t *b = *pp;
        if (b->size >= need) {
            *pp = b->next;
            b->magic_free = BLK_USED;
            b->next = NULL;
            return (void *)(b + 1);
        }
        pp = &b->next;
    }

    uint32_t total = sizeof(blk_hdr_t) + need;
    if (total < need) return NULL;
    if (heap_cur + total > heap_lim || heap_cur + total < heap_cur)
        return NULL;

    /* Leave 512 KB headroom when Build's loadpics() probes max cachesize */
    if (need >= 524288u) {
        uint32_t rem = heap_lim - (heap_cur + total);
        if (rem < BIG_ALLOC_RESERVE)
            return NULL;
    }

    blk_hdr_t *b = (blk_hdr_t *)(uintptr_t)heap_cur;
    heap_cur += total;
    b->size = need;
    b->magic_free = BLK_USED;
    b->next = NULL;
    return (void *)(b + 1);
}

void free(void *ptr)
{
    if (!ptr) return;
    blk_hdr_t *b = ((blk_hdr_t *)ptr) - 1;
    if (b->magic_free != BLK_USED) return;
    b->magic_free = BLK_FREE;
    b->next = free_list;
    free_list = b;
}

void *calloc(size_t nmemb, size_t size)
{
    size_t total = nmemb * size;
    void *p = malloc(total);
    if (p) memset(p, 0, total);
    return p;
}

void *realloc(void *ptr, size_t size)
{
    if (!ptr) return malloc(size);
    if (size == 0) { free(ptr); return NULL; }
    blk_hdr_t *b = ((blk_hdr_t *)ptr) - 1;
    if (b->size >= size) return ptr;
    void *np = malloc(size);
    if (!np) return NULL;
    memcpy(np, ptr, b->size);
    free(ptr);
    return np;
}

/* --- Memory and string routines -------------------------------------------- */
void *memcpy(void *dst, const void *src, size_t n)
{
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    while (n >= 4) {
        *(uint32_t *)d = *(const uint32_t *)s;
        d += 4; s += 4; n -= 4;
    }
    while (n--) *d++ = *s++;
    return dst;
}

void *memmove(void *dst, const void *src, size_t n)
{
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    if (d < s) {
        while (n--) *d++ = *s++;
    } else if (d > s) {
        d += n; s += n;
        while (n--) *--d = *--s;
    }
    return dst;
}

void *memset(void *dst, int c, size_t n)
{
    uint8_t *d = (uint8_t *)dst;
    uint8_t v = (uint8_t)c;
    uint32_t v32 = (uint32_t)v | ((uint32_t)v << 8) | ((uint32_t)v << 16) | ((uint32_t)v << 24);
    while (n >= 4) {
        *(uint32_t *)d = v32;
        d += 4; n -= 4;
    }
    while (n--) *d++ = v;
    return dst;
}

int memcmp(const void *s1, const void *s2, size_t n)
{
    const uint8_t *a = (const uint8_t *)s1;
    const uint8_t *b = (const uint8_t *)s2;
    while (n--) {
        if (*a != *b) return (int)*a - (int)*b;
        a++; b++;
    }
    return 0;
}

void *memchr(const void *s, int c, size_t n)
{
    const uint8_t *p = (const uint8_t *)s;
    uint8_t v = (uint8_t)c;
    while (n--) {
        if (*p == v) return (void *)p;
        p++;
    }
    return NULL;
}

size_t strlen(const char *s)
{
    size_t n = 0;
    while (s[n]) n++;
    return n;
}

char *strcpy(char *dst, const char *src)
{
    char *r = dst;
    while ((*dst++ = *src++) != '\0') {}
    return r;
}

char *strncpy(char *dst, const char *src, size_t n)
{
    size_t i = 0;
    for (; i < n && src[i]; i++) dst[i] = src[i];
    for (; i < n; i++) dst[i] = '\0';
    return dst;
}

char *strcat(char *dst, const char *src)
{
    char *p = dst + strlen(dst);
    while ((*p++ = *src++) != '\0') {}
    return dst;
}

char *strncat(char *dst, const char *src, size_t n)
{
    char *p = dst + strlen(dst);
    while (n-- && *src) *p++ = *src++;
    *p = '\0';
    return dst;
}

int strcmp(const char *s1, const char *s2)
{
    while (*s1 && *s1 == *s2) { s1++; s2++; }
    return (int)(uint8_t)*s1 - (int)(uint8_t)*s2;
}

int strncmp(const char *s1, const char *s2, size_t n)
{
    while (n--) {
        if (*s1 != *s2 || *s1 == '\0')
            return (int)(uint8_t)*s1 - (int)(uint8_t)*s2;
        s1++; s2++;
    }
    return 0;
}

int strcasecmp(const char *s1, const char *s2)
{
    while (*s1 && tolower((uint8_t)*s1) == tolower((uint8_t)*s2)) { s1++; s2++; }
    return tolower((uint8_t)*s1) - tolower((uint8_t)*s2);
}

int strncasecmp(const char *s1, const char *s2, size_t n)
{
    while (n--) {
        int a = tolower((uint8_t)*s1);
        int b = tolower((uint8_t)*s2);
        if (a != b || a == 0) return a - b;
        s1++; s2++;
    }
    return 0;
}

char *strchr(const char *s, int c)
{
    char ch = (char)c;
    while (*s) {
        if (*s == ch) return (char *)s;
        s++;
    }
    return ch == '\0' ? (char *)s : NULL;
}

char *strrchr(const char *s, int c)
{
    char ch = (char)c;
    const char *last = NULL;
    while (*s) {
        if (*s == ch) last = s;
        s++;
    }
    if (ch == '\0') return (char *)s;
    return (char *)last;
}

char *strstr(const char *haystack, const char *needle)
{
    if (!*needle) return (char *)haystack;
    size_t nl = strlen(needle);
    for (; *haystack; haystack++) {
        if (*haystack == *needle && strncmp(haystack, needle, nl) == 0)
            return (char *)haystack;
    }
    return NULL;
}

char *strdup(const char *s)
{
    size_t n = strlen(s) + 1;
    char *p = (char *)malloc(n);
    if (p) memcpy(p, s, n);
    return p;
}

char *strerror(int errnum)
{
    (void)errnum;
    return "error";
}

/* --- Numbers & sorting ----------------------------------------------------- */
long strtol(const char *nptr, char **endptr, int base)
{
    const char *s = nptr;
    while (isspace((uint8_t)*s)) s++;
    int neg = 0;
    if (*s == '-') { neg = 1; s++; }
    else if (*s == '+') s++;
    if (base == 0) {
        if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) { base = 16; s += 2; }
        else if (s[0] == '0') { base = 8; s++; }
        else base = 10;
    } else if (base == 16 && s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) {
        s += 2;
    }
    unsigned long val = 0;
    while (*s) {
        int d;
        if (*s >= '0' && *s <= '9') d = *s - '0';
        else if (*s >= 'a' && *s <= 'z') d = *s - 'a' + 10;
        else if (*s >= 'A' && *s <= 'Z') d = *s - 'A' + 10;
        else break;
        if (d >= base) break;
        val = val * (unsigned long)base + (unsigned long)d;
        s++;
    }
    if (endptr) *endptr = (char *)s;
    return neg ? -(long)val : (long)val;
}

unsigned long strtoul(const char *nptr, char **endptr, int base)
{
    return (unsigned long)strtol(nptr, endptr, base);
}

double strtod(const char *nptr, char **endptr)
{
    if (endptr) {
        const char *s = nptr;
        while (isspace((uint8_t)*s)) s++;
        if (*s == '+' || *s == '-') s++;
        while (*s >= '0' && *s <= '9') s++;
        if (*s == '.') { s++; while (*s >= '0' && *s <= '9') s++; }
        if (*s == 'e' || *s == 'E') {
            s++;
            if (*s == '+' || *s == '-') s++;
            while (*s >= '0' && *s <= '9') s++;
        }
        *endptr = (char *)s;
    }
    return atof(nptr);
}

int atoi(const char *s)  { return (int)strtol(s, NULL, 10); }
long atol(const char *s) { return strtol(s, NULL, 10); }
int abs(int n)           { return n < 0 ? -n : n; }
long labs(long n)        { return n < 0 ? -n : n; }

static void qsort_swap(uint8_t *a, uint8_t *b, size_t sz)
{
    while (sz--) { uint8_t t = *a; *a++ = *b; *b++ = t; }
}

void qsort(void *base, size_t nmemb, size_t size,
           int (*compar)(const void *, const void *))
{
    if (nmemb < 2 || size == 0) return;
    uint8_t *arr = (uint8_t *)base;
    for (size_t gap = nmemb / 2; gap > 0; gap /= 2) {
        for (size_t i = gap; i < nmemb; i++) {
            for (size_t j = i; j >= gap; j -= gap) {
                uint8_t *a = arr + (j - gap) * size;
                uint8_t *b = arr + j * size;
                if (compar(a, b) > 0) qsort_swap(a, b, size);
                else break;
            }
        }
    }
}

char *getenv(const char *name) { (void)name; return NULL; }
int system(const char *cmd)    { (void)cmd; return -1; }
int atexit(void (*fn)(void))   { (void)fn; return 0; }

void exit(int status)
{
    os88_exit_code = status;
    os88_hostcall(HC_EXIT, (uint32_t)status,
                  os88_last_err[0] ? (uint32_t)(uintptr_t)os88_last_err : 0u, 0);
    if (os88_exit_armed) {
        os88_longjmp(os88_jmpbuf, 1);
    }
    for (;;) {}
}

void abort(void) { exit(1); }

/* --- Time & clock ---------------------------------------------------------- */
static uint32_t g_last_clock_yield = 0;

clock_t clock(void)
{
    os88_audio_poll();
    uint32_t ms = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
    if (ms - g_last_clock_yield >= 55u) {
        g_last_clock_yield = ms;
        os88_hostcall(HC_YIELD, 0, 0, 0);
    }
    return ms;
}

time_t time(time_t *tloc)
{
    time_t t = (time_t)(os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0) / 1000u) + 1700000000;
    if (tloc) *tloc = t;
    return t;
}

struct tm *localtime(const time_t *timep)
{
    static struct tm t;
    uint32_t s = timep ? (uint32_t)*timep : (uint32_t)time(NULL);
    t.tm_sec = (int)(s % 60u); s /= 60u;
    t.tm_min = (int)(s % 60u); s /= 60u;
    t.tm_hour = (int)(s % 24u);
    t.tm_mday = 1;
    t.tm_mon = 0;
    t.tm_year = 126;
    t.tm_wday = 0;
    t.tm_yday = 0;
    t.tm_isdst = 0;
    return &t;
}

/* --- Formatted output (vsnprintf / snprintf / printf / fprintf) ------------ */
static void fmt_emit(char *buf, size_t cap, size_t *pos, char c)
{
    if (buf && *pos + 1 < cap) buf[*pos] = c;
    (*pos)++;
}

int vsnprintf(char *buf, size_t size, const char *fmt, va_list ap)
{
    size_t pos = 0;
    for (; *fmt; fmt++) {
        if (*fmt != '%') {
            fmt_emit(buf, size, &pos, *fmt);
            continue;
        }
        fmt++;
        if (*fmt == '%') { fmt_emit(buf, size, &pos, '%'); continue; }

        int left = 0, zero = 0, width = 0, prec = -1;
        while (*fmt == '-' || *fmt == '0' || *fmt == '+' || *fmt == ' ') {
            if (*fmt == '-') left = 1;
            if (*fmt == '0') zero = 1;
            fmt++;
        }
        if (*fmt == '*') { width = va_arg(ap, int); fmt++; }
        else while (*fmt >= '0' && *fmt <= '9') { width = width * 10 + (*fmt++ - '0'); }
        if (*fmt == '.') {
            fmt++;
            prec = 0;
            if (*fmt == '*') { prec = va_arg(ap, int); fmt++; }
            else while (*fmt >= '0' && *fmt <= '9') { prec = prec * 10 + (*fmt++ - '0'); }
        }
        int is_long = 0;
        while (*fmt == 'l' || *fmt == 'h' || *fmt == 'z') {
            if (*fmt == 'l') is_long++;
            fmt++;
        }
        char spec = *fmt;
        if (!spec) break;

        if (spec == 'c') {
            char ch = (char)va_arg(ap, int);
            if (!left) for (int i = 1; i < width; i++) fmt_emit(buf, size, &pos, ' ');
            fmt_emit(buf, size, &pos, ch);
            if (left) for (int i = 1; i < width; i++) fmt_emit(buf, size, &pos, ' ');
        } else if (spec == 's') {
            const char *s = va_arg(ap, const char *);
            if (!s) s = "(null)";
            int len = (int)strlen(s);
            if (prec >= 0 && prec < len) len = prec;
            if (!left) for (int i = len; i < width; i++) fmt_emit(buf, size, &pos, ' ');
            for (int i = 0; i < len; i++) fmt_emit(buf, size, &pos, s[i]);
            if (left) for (int i = len; i < width; i++) fmt_emit(buf, size, &pos, ' ');
        } else if (spec == 'd' || spec == 'i' || spec == 'u' ||
                   spec == 'x' || spec == 'X' || spec == 'p' || spec == 'o') {
            char tmp[32];
            int neg = 0;
            uint32_t uval;
            if (spec == 'd' || spec == 'i') {
                int32_t v = (int32_t)va_arg(ap, int);
                if (v < 0) { neg = 1; uval = (uint32_t)(-(int64_t)v); }
                else uval = (uint32_t)v;
            } else if (spec == 'p') {
                uval = (uint32_t)(uintptr_t)va_arg(ap, void *);
            } else {
                uval = (uint32_t)va_arg(ap, unsigned int);
            }
            (void)is_long;
            uint32_t base = (spec == 'x' || spec == 'X' || spec == 'p') ? 16u : (spec == 'o' ? 8u : 10u);
            const char *digits = (spec == 'X') ? "0123456789ABCDEF" : "0123456789abcdef";
            int n = 0;
            if (uval == 0) tmp[n++] = '0';
            else while (uval) { tmp[n++] = digits[uval % base]; uval /= base; }
            int zpad = (prec > n) ? (prec - n) : 0;
            int total = n + zpad + neg + (spec == 'p' ? 2 : 0);
            char padc = (zero && !left && prec < 0) ? '0' : ' ';
            if (!left && padc == ' ') for (int i = total; i < width; i++) fmt_emit(buf, size, &pos, ' ');
            if (neg) fmt_emit(buf, size, &pos, '-');
            if (spec == 'p') { fmt_emit(buf, size, &pos, '0'); fmt_emit(buf, size, &pos, 'x'); }
            if (!left && padc == '0') for (int i = total; i < width; i++) fmt_emit(buf, size, &pos, '0');
            for (int i = 0; i < zpad; i++) fmt_emit(buf, size, &pos, '0');
            for (int i = n - 1; i >= 0; i--) fmt_emit(buf, size, &pos, tmp[i]);
            if (left) for (int i = total; i < width; i++) fmt_emit(buf, size, &pos, ' ');
        } else if (spec == 'f' || spec == 'g') {
            char fb[48];
            int n = os88_fmt_double(fb, va_arg(ap, double), prec);
            int total = n;
            if (!left) for (int i = total; i < width; i++) fmt_emit(buf, size, &pos, ' ');
            for (int i = 0; i < n; i++) fmt_emit(buf, size, &pos, fb[i]);
            if (left) for (int i = total; i < width; i++) fmt_emit(buf, size, &pos, ' ');
        }
    }
    if (buf && size > 0) buf[pos < size ? pos : size - 1] = '\0';
    return (int)pos;
}

int vsprintf(char *buf, const char *fmt, va_list ap)
{
    return vsnprintf(buf, 0x7FFFFFFFu, fmt, ap);
}

int snprintf(char *buf, size_t size, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, size, fmt, ap);
    va_end(ap);
    return r;
}

int sprintf(char *buf, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, 0x7FFFFFFFu, fmt, ap);
    va_end(ap);
    return r;
}

int sscanf(const char *str, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int matched = 0;
    const char *s = str;
    while (*fmt && *s) {
        if (isspace((uint8_t)*fmt)) {
            while (isspace((uint8_t)*s)) s++;
            fmt++;
            continue;
        }
        if (*fmt != '%') {
            if (*s != *fmt) break;
            s++; fmt++;
            continue;
        }
        fmt++;
        if (*fmt == 'l') fmt++;
        if (*fmt == 'd' || *fmt == 'i' || *fmt == 'x' || *fmt == 'u') {
            while (isspace((uint8_t)*s)) s++;
            char *end = NULL;
            int base = (*fmt == 'x') ? 16 : (*fmt == 'i' ? 0 : 10);
            long v = strtol(s, &end, base);
            if (end == s) break;
            int *out = va_arg(ap, int *);
            *out = (int)v;
            s = end;
            matched++;
            fmt++;
        } else if (*fmt == 's') {
            while (isspace((uint8_t)*s)) s++;
            char *out = va_arg(ap, char *);
            int any = 0;
            while (*s && !isspace((uint8_t)*s)) { *out++ = *s++; any = 1; }
            *out = '\0';
            if (!any) break;
            matched++;
            fmt++;
        } else if (*fmt == '[') {
            /* %[set] / %[^set]: scriplib reads every quoted CFG string with
             * "\"%[^\"]\"" in place - dest trails src, so a forward copy is safe */
            const char *set = ++fmt;
            int neg = (*set == '^');
            if (neg) set++;
            const char *end = set;
            if (*end == ']') end++;             /* a leading ']' is literal */
            while (*end && *end != ']') end++;
            if (!*end) break;
            char *out = va_arg(ap, char *);
            int any = 0;
            while (*s) {
                const char *c = set;
                while (c < end && *c != *s) c++;
                if ((c < end) == neg) break;
                *out++ = *s++;
                any = 1;
            }
            *out = '\0';
            if (!any) break;
            matched++;
            fmt = end + 1;
        } else {
            break;
        }
    }
    va_end(ap);
    return matched;
}

/* --- Unified POSIX fd + FILE * I/O over 32KB 64KB-aligned bounce buffer --- */
#define MAX_FILES 16
#define IO_CHUNK  32768u

/* 64KB-aligned bounce buffer: lies inside a SINGLE 64KB arena window */
static uint8_t  io_cache[IO_CHUNK] __attribute__((aligned(65536)));
static uint32_t cache_handle = 0;
static uint32_t cache_base   = 0;
static uint32_t cache_len    = 0;

/* Write-back staging buffer (shares io_cache when flushing; one open writer at a time) */
static uint8_t  wr_buf[IO_CHUNK];
static uint32_t wr_handle = 0;
static uint32_t wr_off    = 0;
static uint32_t wr_fill   = 0;

struct _OS88_FILE {
    uint32_t handle;    /* 1..MAX_FILES, 0 = unused, 0xFF = stdio */
    uint32_t pos;
    uint32_t size;
    uint8_t  writable;
    uint8_t  eof;
    uint8_t  err;
};

static struct _OS88_FILE file_slots[MAX_FILES];
static struct _OS88_FILE std_in_f  = { 0xFF, 0, 0, 0, 1, 0 };
static struct _OS88_FILE std_out_f = { 0xFF, 0, 0, 1, 0, 0 };
static struct _OS88_FILE std_err_f = { 0xFF, 0, 0, 1, 0, 0 };

FILE *stdin  = &std_in_f;
FILE *stdout = &std_out_f;
FILE *stderr = &std_err_f;

static os88_open_req_t g_open_req;
static os88_io_req_t   g_io_req;
static char            g_path_buf[64];

static int      g_startup_yielding = 0;
static uint32_t g_last_startup_yield = 0;

void os88_set_startup_yielding(int on)
{
    g_startup_yielding = on;
    g_last_startup_yield = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
}

static const char *strip_path(const char *path)
{
    if (!path) return "";
    const char *p = path;
    while (p[0] == '.' && (p[1] == '/' || p[1] == '\\')) p += 2;
    const char *slash = strrchr(p, '/');
    const char *bslash = strrchr(p, '\\');
    if (bslash && (!slash || bslash > slash)) slash = bslash;
    return slash ? (slash + 1) : p;
}

static int flush_wr_buf(void)
{
    if (wr_handle == 0 || wr_fill == 0) return 0;
    cache_handle = 0; cache_len = 0;    /* io_cache is the bounce: no reader's window */
    memcpy(io_cache, wr_buf, wr_fill);
    g_io_req.handle  = wr_handle;
    g_io_req.offset  = wr_off;
    g_io_req.buf_ptr = (uint32_t)(uintptr_t)io_cache;
    g_io_req.len     = wr_fill;
    uint32_t put = os88_hostcall(HC_FILE_WRITE, (uint32_t)(uintptr_t)&g_io_req, 0, 0);
    if (put == 0) {
        wr_fill = 0;
        return -1;
    }
    wr_off += put;
    wr_fill = 0;
    return 0;
}

static struct _OS88_FILE *open_slot(const char *path, int wr)
{
    const char *base = strip_path(path);
    size_t n = strlen(base);
    if (n == 0 || n >= sizeof(g_path_buf)) {
        errno = ENOENT;
        return NULL;
    }
    memcpy(g_path_buf, base, n + 1);

    if (wr && wr_handle != 0)
        flush_wr_buf();

    g_open_req.name_ptr = (uint32_t)(uintptr_t)g_path_buf;
    g_open_req.mode     = wr ? 1u : 0u;
    g_open_req.out_size = 0;

    uint32_t h = os88_hostcall(HC_FILE_OPEN, (uint32_t)(uintptr_t)&g_open_req, 0, 0);
    if (h == 0 || h > MAX_FILES) {
        errno = ENOENT;
        return NULL;
    }
    struct _OS88_FILE *fp = &file_slots[h - 1];
    fp->handle   = h;
    fp->pos      = 0;
    fp->size     = g_open_req.out_size;
    fp->writable = wr ? 1 : 0;
    fp->eof      = 0;
    fp->err      = 0;
    if (cache_handle == h) { cache_handle = 0; cache_len = 0; }
    if (wr) {
        wr_handle = h;
        wr_off    = 0;
        wr_fill   = 0;
    }
    return fp;
}

static void close_slot(struct _OS88_FILE *fp)
{
    if (!fp || fp->handle == 0 || fp->handle == 0xFF) return;
    if (wr_handle == fp->handle) {
        if (flush_wr_buf() != 0)
            fp->err = 1;
        wr_handle = 0;
        wr_off = 0;
        wr_fill = 0;
    }
    if (cache_handle == fp->handle) { cache_handle = 0; cache_len = 0; }
    os88_hostcall(HC_FILE_CLOSE, fp->handle, 0, 0);
    fp->handle = 0;
}

static size_t read_slot(struct _OS88_FILE *fp, void *ptr, size_t total)
{
    if (!fp || fp->handle == 0 || fp->handle == 0xFF || total == 0) return 0;
    if (fp->pos >= fp->size) { fp->eof = 1; return 0; }
    if (fp->pos + total > fp->size) total = fp->size - fp->pos;

    uint8_t *dst = (uint8_t *)ptr;
    size_t done = 0;
    while (done < total) {
        uint32_t off = fp->pos;
        if (cache_handle == fp->handle &&
            off >= cache_base && off < cache_base + cache_len) {
            uint32_t avail = (cache_base + cache_len) - off;
            uint32_t take = (uint32_t)(total - done);
            if (take > avail) take = avail;
            memcpy(dst + done, io_cache + (off - cache_base), take);
            done += take;
            fp->pos += take;
            continue;
        }
        /* Refill 32KB cluster-aligned cache chunk from disk. wr_buf is separate
         * from io_cache, but flush_wr_buf bounces through io_cache and drops
         * whatever window was cached there. */
        uint32_t sec_off = off & ~4095u;
        uint32_t req_len = (total <= 8192u) ? 16384u : IO_CHUNK;
        g_io_req.handle  = fp->handle;
        g_io_req.offset  = sec_off;
        g_io_req.buf_ptr = (uint32_t)(uintptr_t)io_cache;
        g_io_req.len     = req_len;
        uint32_t got = os88_hostcall(HC_FILE_READ, (uint32_t)(uintptr_t)&g_io_req, 0, 0);
        os88_audio_poll();
        {
            uint32_t now = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
            if (now - g_last_startup_yield >= 55u) {
                g_last_startup_yield = now;
                os88_duke_yield();
            }
        }
        if (got == 0 || off >= sec_off + got) { fp->eof = 1; break; }

        cache_handle = fp->handle;
        cache_base   = sec_off;
        cache_len    = got;
    }
    return done;
}

static size_t write_slot(struct _OS88_FILE *fp, const void *ptr, size_t total)
{
    if (!fp || total == 0) return 0;
    if (fp->handle == 0xFF) {
        os88_hostcall(HC_LOG, (uint32_t)(uintptr_t)ptr, (uint32_t)total, 0);
        return total;
    }
    if (!fp->writable || fp->handle == 0) return 0;
    if (fp->pos != fp->size) {          /* HC_FILE_WRITE only appends: refuse */
        fp->err = 1;                    /* a seek-back write, never misplace it */
        return 0;
    }
    if (wr_handle != fp->handle) {
        if (wr_handle != 0) flush_wr_buf();
        wr_handle = fp->handle;
        wr_off    = fp->pos;
        wr_fill   = 0;
    }
    const uint8_t *src = (const uint8_t *)ptr;
    size_t done = 0;
    while (done < total) {
        uint32_t space = IO_CHUNK - wr_fill;
        uint32_t take = (uint32_t)(total - done);
        if (take > space) take = space;
        memcpy(wr_buf + wr_fill, src + done, take);
        wr_fill += take;
        fp->pos += take;
        if (fp->pos > fp->size) fp->size = fp->pos;
        done += take;
        if (wr_fill == IO_CHUNK) {
            if (flush_wr_buf() != 0) {
                fp->err = 1;
                break;
            }
        }
    }
    return done;
}

/* POSIX fd wrappers (fd 0/1/2 = stdio, fd 3..18 = file_slots[0..15]) */
int open(const char *path, int oflag, ...)
{
    int wr = (oflag & (O_WRONLY | O_RDWR | O_CREAT | O_TRUNC)) != 0;
    struct _OS88_FILE *fp = open_slot(path, wr);
    if (!fp) return -1;
    return (int)(fp - file_slots) + 3;
}

int close(int fd)
{
    if (fd < 3 || fd >= 3 + MAX_FILES) return -1;
    struct _OS88_FILE *fp = &file_slots[fd - 3];
    if (fp->handle == 0) return -1;
    close_slot(fp);
    return 0;
}

ssize_t read(int fd, void *buf, size_t count)
{
    if (fd < 3 || fd >= 3 + MAX_FILES) return -1;
    struct _OS88_FILE *fp = &file_slots[fd - 3];
    if (fp->handle == 0) return -1;
    return (ssize_t)read_slot(fp, buf, count);
}

ssize_t write(int fd, const void *buf, size_t count)
{
    if (fd == 1 || fd == 2) {
        os88_hostcall(HC_LOG, (uint32_t)(uintptr_t)buf, (uint32_t)count, 0);
        return (ssize_t)count;
    }
    if (fd < 3 || fd >= 3 + MAX_FILES) return -1;
    struct _OS88_FILE *fp = &file_slots[fd - 3];
    if (fp->handle == 0) return -1;
    return (ssize_t)write_slot(fp, buf, count);
}

off_t lseek(int fd, off_t offset, int whence)
{
    if (fd < 3 || fd >= 3 + MAX_FILES) return -1;
    struct _OS88_FILE *fp = &file_slots[fd - 3];
    if (fp->handle == 0) return -1;
    int64_t npos = 0;
    if (whence == SEEK_SET) npos = offset;
    else if (whence == SEEK_CUR) npos = (int64_t)fp->pos + offset;
    else if (whence == SEEK_END) npos = (int64_t)fp->size + offset;
    else return -1;
    if (npos < 0) npos = 0;
    fp->pos = (uint32_t)npos;
    fp->eof = 0;
    return (off_t)fp->pos;
}

int fstat(int fd, struct stat *st)
{
    if (fd < 3 || fd >= 3 + MAX_FILES) return -1;
    struct _OS88_FILE *fp = &file_slots[fd - 3];
    if (fp->handle == 0) return -1;
    if (st) {
        st->st_size = fp->size;
        st->st_mode = S_IFREG;
    }
    return 0;
}

/* stdio FILE * wrappers */
FILE *fopen(const char *path, const char *mode)
{
    if (!path || !mode) return NULL;
    int wr = (strchr(mode, 'w') != NULL || strchr(mode, 'a') != NULL || strchr(mode, '+') != NULL);
    return open_slot(path, wr);
}

int fclose(FILE *fp)
{
    if (!fp || fp->handle == 0 || fp->handle == 0xFF) return 0;
    close_slot(fp);
    return 0;
}

size_t fread(void *ptr, size_t size, size_t nmemb, FILE *fp)
{
    size_t total = size * nmemb;
    if (total == 0) return 0;
    size_t done = read_slot(fp, ptr, total);
    return size ? (done / size) : 0;
}

size_t fwrite(const void *ptr, size_t size, size_t nmemb, FILE *fp)
{
    size_t total = size * nmemb;
    if (!fp || total == 0) return 0;
    if (fp->handle == 0xFF) {
        os88_hostcall(HC_LOG, (uint32_t)(uintptr_t)ptr, (uint32_t)total, 0);
        return nmemb;
    }
    size_t done = write_slot(fp, ptr, total);
    return size ? (done / size) : 0;
}

int fseek(FILE *fp, long offset, int whence)
{
    if (!fp || fp->handle == 0 || fp->handle == 0xFF) return -1;
    int64_t npos = 0;
    if (whence == SEEK_SET) npos = offset;
    else if (whence == SEEK_CUR) npos = (int64_t)fp->pos + offset;
    else if (whence == SEEK_END) npos = (int64_t)fp->size + offset;
    else return -1;
    if (npos < 0) npos = 0;
    fp->pos = (uint32_t)npos;
    fp->eof = 0;
    return 0;
}

long ftell(FILE *fp)
{
    if (!fp || fp->handle == 0 || fp->handle == 0xFF) return -1;
    return (long)fp->pos;
}

int feof(FILE *fp)   { return fp ? fp->eof : 1; }
int ferror(FILE *fp) { return fp ? fp->err : 1; }
int fflush(FILE *fp)
{
    if (fp && fp->handle != 0 && fp->handle != 0xFF && wr_handle == fp->handle)
        return flush_wr_buf();
    return 0;
}

int fgetc(FILE *fp)
{
    uint8_t c;
    return (fread(&c, 1, 1, fp) == 1) ? (int)c : EOF;
}

int fputc(int c, FILE *fp)
{
    uint8_t ch = (uint8_t)c;
    return (fwrite(&ch, 1, 1, fp) == 1) ? (int)ch : EOF;
}

char *fgets(char *s, int size, FILE *fp)
{
    if (!s || size <= 0) return NULL;
    int i = 0;
    while (i + 1 < size) {
        int c = fgetc(fp);
        if (c == EOF) {
            if (i == 0) return NULL;
            break;
        }
        s[i++] = (char)c;
        if (c == '\n') break;
    }
    s[i] = '\0';
    return s;
}

int fputs(const char *s, FILE *fp)
{
    size_t n = strlen(s);
    return (fwrite(s, 1, n, fp) == n) ? 0 : EOF;
}

int putchar(int c) { return fputc(c, stdout); }
int puts(const char *s) { fputs(s, stdout); return fputc('\n', stdout); }
int getchar(void) { return 'y'; }

int vfprintf(FILE *fp, const char *fmt, va_list ap)
{
    static char line[512];
    int n = vsnprintf(line, sizeof(line), fmt, ap);
    if (n > 0) {
        size_t len = (size_t)n < sizeof(line) ? (size_t)n : sizeof(line) - 1;
        if (fp == stderr && len > 0) {
            size_t m = len < sizeof(os88_last_err) - 1 ? len : sizeof(os88_last_err) - 1;
            memcpy(os88_last_err, line, m);
            os88_last_err[m] = '\0';
        }
        fwrite(line, 1, len, fp ? fp : stdout);
    }
    return n;
}

int vprintf(const char *fmt, va_list ap) { return vfprintf(stdout, fmt, ap); }

int fprintf(FILE *fp, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int r = vfprintf(fp, fmt, ap);
    va_end(ap);
    return r;
}

int printf(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int r = vfprintf(stdout, fmt, ap);
    va_end(ap);
    return r;
}

int remove(const char *path)
{
    const char *base = strip_path(path);
    size_t n = strlen(base);
    if (n == 0 || n >= sizeof(g_path_buf)) return -1;
    memcpy(g_path_buf, base, n + 1);
    return os88_hostcall(HC_FILE_DELETE, (uint32_t)(uintptr_t)g_path_buf, 0, 0) == 0 ? 0 : -1;
}

int rename(const char *o, const char *n) { (void)o; (void)n; return -1; }
int unlink(const char *path) { return remove(path); }
int isatty(int fd) { (void)fd; return 0; }
int mkdir(const char *path, mode_t mode) { (void)path; (void)mode; return 0; }

int access(const char *path, int mode)
{
    (void)mode;
    const char *base = strip_path(path);
    size_t n = strlen(base);
    if (n == 0 || n >= sizeof(g_path_buf)) return -1;
    memcpy(g_path_buf, base, n + 1);
    return os88_hostcall(HC_FILE_EXISTS, (uint32_t)(uintptr_t)g_path_buf, 0, 0) ? 0 : -1;
}

int stat(const char *path, struct stat *st)
{
    if (access(path, F_OK) != 0) return -1;
    if (st) { st->st_size = 0; st->st_mode = S_IFREG; }
    return 0;
}

int usleep(unsigned int usec)
{
    os88_audio_poll();
    os88_hostcall(HC_YIELD, usec / 1000u, 0, 0);
    return 0;
}

/* --- opendir / readdir / closedir ----------------------------------------- */
struct _OS88_DIR {
    uint32_t token;
    int      done;
    int      grp;       /* 1 = host's GRP still to list, 2 = listed (skip it) */
    struct dirent ent;
};

static struct _OS88_DIR g_dir;
static char             g_dir_name_buf[16];
static os88_sysinfo_t   g_dir_info;

DIR *opendir(const char *name)
{
    (void)name;
    g_dir.token = 0;
    g_dir.done = 0;
    /* the GRP the host chose (double-clicked or found) lists first, so
     * findGRPToUse's first duke3d*.grp is the one the user opened */
    os88_hostcall(HC_GET_INFO, (uint32_t)(uintptr_t)&g_dir_info, 0, 0);
    g_dir.grp = g_dir_info.grp_name[0] ? 1 : 0;
    return &g_dir;
}

struct dirent *readdir(DIR *dirp)
{
    if (!dirp || dirp->done) return NULL;
    if (dirp->grp == 1) {
        dirp->grp = 2;
        memcpy(g_dir_name_buf, g_dir_info.grp_name, sizeof g_dir_name_buf);
        g_dir_name_buf[sizeof g_dir_name_buf - 1] = '\0';
    } else {
        do {
            uint32_t next = os88_hostcall(HC_FILE_LIST, dirp->token,
                                          (uint32_t)(uintptr_t)g_dir_name_buf, 0);
            if (next == 0) {
                dirp->done = 1;
                return NULL;
            }
            dirp->token = next;
        } while (dirp->grp && strcasecmp(g_dir_name_buf, g_dir_info.grp_name) == 0);
    }
    size_t len = strlen(g_dir_name_buf);
    if (len > 255) len = 255;
    memcpy(dirp->ent.d_name, g_dir_name_buf, len + 1);
    dirp->ent.d_namlen = (uint8_t)len;
    return &dirp->ent;
}

int closedir(DIR *dirp)
{
    (void)dirp;
    return 0;
}

/* --- 64-bit integer divide/modulo for i386 (2 DIVLs when divisor < 2^32) -- */
static uint64_t udivmod64(uint64_t n, uint64_t d, uint64_t *rem)
{
    if (d == 0) { *rem = n; return ~0ULL; }
    if ((d >> 32) == 0) {
        uint32_t d32 = (uint32_t)d, hi = (uint32_t)(n >> 32), lo = (uint32_t)n;
        uint32_t qhi = hi / d32, r = hi % d32, qlo;
        __asm__("divl %4" : "=a"(qlo), "=d"(r) : "a"(lo), "d"(r), "rm"(d32));
        *rem = r;
        return ((uint64_t)qhi << 32) | qlo;
    }
    uint64_t q = 0, r = 0;
    for (int i = 63; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1u);
        if (r >= d) { r -= d; q |= (1ULL << i); }
    }
    *rem = r;
    return q;
}

uint64_t __udivdi3(uint64_t n, uint64_t d)
{
    uint64_t r;
    return udivmod64(n, d, &r);
}

uint64_t __umoddi3(uint64_t n, uint64_t d)
{
    uint64_t r;
    udivmod64(n, d, &r);
    return r;
}

int64_t __divdi3(int64_t n, int64_t d)
{
    int neg = ((n < 0) ^ (d < 0));
    uint64_t un = n < 0 ? (uint64_t)(-n) : (uint64_t)n;
    uint64_t ud = d < 0 ? (uint64_t)(-d) : (uint64_t)d;
    uint64_t q = __udivdi3(un, ud);
    return neg ? -(int64_t)q : (int64_t)q;
}

int64_t __moddi3(int64_t n, int64_t d)
{
    uint64_t un = n < 0 ? (uint64_t)(-n) : (uint64_t)n;
    uint64_t ud = d < 0 ? (uint64_t)(-d) : (uint64_t)d;
    uint64_t r = __umoddi3(un, ud);
    return n < 0 ? -(int64_t)r : (int64_t)r;
}

long filelength(int fd)
{
    struct stat st;
    if (fstat(fd, &st) != 0) return -1L;
    return (long)st.st_size;
}

static uint32_t g_rand_seed = 1u;

void srand(unsigned int seed)
{
    g_rand_seed = seed;
}

int rand(void)
{
    g_rand_seed = g_rand_seed * 1103515245u + 12345u;
    return (int)((g_rand_seed >> 16) & 0x7FFFu);
}

char *strtok(char *str, const char *delim)
{
    static char *s_next = NULL;
    if (str) s_next = str;
    if (!s_next) return NULL;
    while (*s_next && strchr(delim, *s_next)) s_next++;
    if (!*s_next) {
        s_next = NULL;
        return NULL;
    }
    char *tok = s_next;
    while (*s_next && !strchr(delim, *s_next)) s_next++;
    if (*s_next) *s_next++ = '\0';
    else s_next = NULL;
    return tok;
}
