#ifndef VXC_LIBC_H
#define VXC_LIBC_H

#include <stdint.h>
#include <stddef.h>

void *vxc_memset(void *dst, int c, uint32_t n);
void *vxc_memcpy(void *dst, const void *src, uint32_t n);
void *vxc_memmove(void *dst, const void *src, uint32_t n);
uint32_t vxc_strlen(const char *s);
int vxc_strcmp(const char *a, const char *b);
int vxc_snprintf(char *buf, uint32_t cap, const char *fmt, ...);
void vxc_log(const char *s);

/* Compiler-friendly freestanding aliases */
#ifndef VXC_HOST_TEST
void *memset(void *dst, int c, size_t n);
void *memcpy(void *dst, const void *src, size_t n);
void *memmove(void *dst, const void *src, size_t n);
size_t strlen(const char *s);
#endif

/* Fixed-point trig: angle in 0..1023 (full circle), result in -16384..+16384 */
#define VXC_TRIG_SHIFT  14
#define VXC_TRIG_ONE    (1 << VXC_TRIG_SHIFT) /* 16384 */
#define VXC_ANG_MASK    1023u

extern const int16_t vxc_sin_tab[1024];

static inline int32_t vxc_sin(int32_t ang)
{
    return (int32_t)vxc_sin_tab[(uint32_t)ang & VXC_ANG_MASK];
}

static inline int32_t vxc_cos(int32_t ang)
{
    return (int32_t)vxc_sin_tab[((uint32_t)ang + 256u) & VXC_ANG_MASK];
}

uint32_t vxc_isqrt32(uint32_t x);
int32_t  vxc_atan2_1024(int32_t dy, int32_t dx);

/* Fast deterministic xorshift32 PRNG */
typedef struct {
    uint32_t s;
} vxc_rng_t;

static inline void vxc_rng_seed(vxc_rng_t *r, uint32_t seed)
{
    r->s = seed ? seed : 0xA3C59AC3u;
}

static inline uint32_t vxc_rng_next(vxc_rng_t *r)
{
    uint32_t x = r->s;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    r->s = x;
    return x;
}

static inline int32_t vxc_abs32(int32_t x)
{
    return x < 0 ? -x : x;
}

static inline int32_t vxc_clamp32(int32_t x, int32_t lo, int32_t hi)
{
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

#endif /* VXC_LIBC_H */
