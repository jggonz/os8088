/* t_doomfloat.c - host check of apps/doom/os88float.c's INTEGER path against
 * the host's IEEE-754 hardware (SPEC.md 141.3.1). Built and run by
 * tests/unit/t_doomfloat.py; the x87 path is i386-only and is exercised in
 * an emulator, not here. Exit status 0 = every comparison agreed. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

uint32_t __addsf3(uint32_t, uint32_t);
uint32_t __subsf3(uint32_t, uint32_t);
uint32_t __mulsf3(uint32_t, uint32_t);
uint32_t __divsf3(uint32_t, uint32_t);
uint64_t __adddf3(uint64_t, uint64_t);
uint64_t __subdf3(uint64_t, uint64_t);
uint64_t __muldf3(uint64_t, uint64_t);
uint64_t __divdf3(uint64_t, uint64_t);
uint64_t __extendsfdf2(uint32_t);
uint32_t __truncdfsf2(uint64_t);
uint32_t __floatsisf(int32_t);
uint32_t __floatunsisf(uint32_t);
uint64_t __floatsidf(int32_t);
uint64_t __floatunsidf(uint32_t);
int32_t  __fixsfsi(uint32_t);
int32_t  __fixdfsi(uint64_t);
int __ltsf2(uint32_t, uint32_t);
int __gesf2(uint32_t, uint32_t);
int __eqsf2(uint32_t, uint32_t);
int __ltdf2(uint64_t, uint64_t);
int __gtdf2(uint64_t, uint64_t);
int __unorddf2(uint64_t, uint64_t);
double os88_atof(const char *);
double os88_floor(double);
double os88_ceil(double);
double os88_fabs(double);
int os88_fmt_double(char *, double, int);
void os88_float_init(int);

static uint64_t rs = 0x9E3779B97F4A7C15ULL;
static uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }

static uint32_t fb(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static float bf(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
static uint64_t db(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
static double bd(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }

static long fails, checks;
static void same32(const char *what, uint32_t a, uint32_t b, uint32_t got, uint32_t want)
{
    checks++;
    if (got == want) return;
    if (isnan(bf(got)) && isnan(bf(want))) return;
    if (fails++ < 20)
        printf("FAIL %s(%08x, %08x) = %08x want %08x\n", what, a, b, got, want);
}
static void same64(const char *what, uint64_t a, uint64_t b, uint64_t got, uint64_t want)
{
    checks++;
    if (got == want) return;
    if (isnan(bd(got)) && isnan(bd(want))) return;
    if (fails++ < 20)
        printf("FAIL %s(%016llx, %016llx) = %016llx want %016llx\n", what,
               (unsigned long long)a, (unsigned long long)b,
               (unsigned long long)got, (unsigned long long)want);
}

/* random float: half arbitrary patterns (subnormals, inf, NaN included),
 * half "nearby" exponents so additions actually cancel and round */
static uint32_t rf(void)
{
    uint32_t r = (uint32_t)rnd();
    switch (rnd() % 8) {
    case 0: return r & 0x807FFFFFu;                         /* subnormal/zero */
    case 1: return (r & 0x80000000u) | 0x7F800000u;         /* inf */
    case 2: return (r & 0x80FFFFFFu) | 0x3F000000u;         /* near 1 */
    case 3: return (r & 0x81FFFFFFu) | 0x3E000000u;
    default: return r;
    }
}
static uint64_t rd(void)
{
    uint64_t r = rnd();
    switch (rnd() % 8) {
    case 0: return r & 0x800FFFFFFFFFFFFFULL;
    case 1: return (r & 0x8000000000000000ULL) | 0x7FF0000000000000ULL;
    case 2: return (r & 0x801FFFFFFFFFFFFFULL) | 0x3FE0000000000000ULL;
    case 3: return (r & 0x803FFFFFFFFFFFFFULL) | 0x3FC0000000000000ULL;
    default: return r;
    }
}

int main(int argc, char **argv)
{
    os88_float_init(0);
    long n = argc > 1 ? atol(argv[1]) : 400000;  /* the fast row's count */
    for (long i = 0; i < n; i++) {
        uint32_t a = rf(), b = rf();
        same32("add", a, b, __addsf3(a, b), fb(bf(a) + bf(b)));
        same32("sub", a, b, __subsf3(a, b), fb(bf(a) - bf(b)));
        same32("mul", a, b, __mulsf3(a, b), fb(bf(a) * bf(b)));
        same32("div", a, b, __divsf3(a, b), fb(bf(a) / bf(b)));
        same64("ext", a, 0, __extendsfdf2(a), db((double)bf(a)));
        int lt = bf(a) < bf(b), ge = bf(a) >= bf(b), eq = bf(a) == bf(b);
        checks += 3;
        if ((__ltsf2(a, b) < 0) != lt || (__gesf2(a, b) >= 0) != ge || (__eqsf2(a, b) == 0) != eq)
            if (fails++ < 20) printf("FAIL cmp32 %08x %08x\n", a, b);
        float fa = bf(a);
        if (!isnan(fa) && fa > -2147483648.0f && fa < 2147483648.0f) {
            checks++;
            if (__fixsfsi(a) != (int32_t)fa && fails++ < 20) printf("FAIL fixsfsi %08x\n", a);
        }
        int32_t k = (int32_t)rnd();
        same32("floatsisf", (uint32_t)k, 0, __floatsisf(k), fb((float)k));
        same32("floatunsisf", (uint32_t)k, 0, __floatunsisf((uint32_t)k), fb((float)(uint32_t)k));
        same64("floatsidf", (uint32_t)k, 0, __floatsidf(k), db((double)k));
        same64("floatunsidf", (uint32_t)k, 0, __floatunsidf((uint32_t)k), db((double)(uint32_t)k));

        uint64_t c = rd(), d = rd();
        same64("dadd", c, d, __adddf3(c, d), db(bd(c) + bd(d)));
        same64("dsub", c, d, __subdf3(c, d), db(bd(c) - bd(d)));
        same64("dmul", c, d, __muldf3(c, d), db(bd(c) * bd(d)));
        same64("ddiv", c, d, __divdf3(c, d), db(bd(c) / bd(d)));
        same32("trunc", (uint32_t)(c >> 32), (uint32_t)c, __truncdfsf2(c), fb((float)bd(c)));
        checks += 3;
        if ((__ltdf2(c, d) < 0) != (bd(c) < bd(d)) || (__gtdf2(c, d) > 0) != (bd(c) > bd(d))
            || (__unorddf2(c, d) != 0) != (isnan(bd(c)) || isnan(bd(d))))
            if (fails++ < 20) printf("FAIL cmp64 %016llx %016llx\n",
                                     (unsigned long long)c, (unsigned long long)d);
        double dc = bd(c);
        if (!isnan(dc) && dc > -2147483649.0 && dc < 2147483648.0) {
            checks++;
            if (__fixdfsi(c) != (int32_t)dc && fails++ < 20) printf("FAIL fixdfsi %016llx\n",
                                                                    (unsigned long long)c);
        }
        if (!isnan(dc)) {
            same64("floor", c, 0, db(os88_floor(dc)), db(floor(dc)));
            same64("ceil", c, 0, db(os88_ceil(dc)), db(ceil(dc)));
        }
        same64("fabs", c, 0, db(os88_fabs(dc)), db(fabs(dc)));
    }

    /* atof against strtod: the config strings DOOM writes, then random ones */
    static const char *const fixed[] = {
        "2.000000", "0.650000", "1", "-1.5", "0", "-0", "  3.25", "1e3",
        "1.0E-3", "123456789", "0.1", "1e300", "1e-300", "6.02214076e23",
        "4.9e-324", "1e400", "abc", "", "+7.", ".5", "-.25e+2",
    };
    char s[64];
    for (unsigned i = 0; i < sizeof fixed / sizeof fixed[0]; i++) {
        double want = strtod(fixed[i], NULL), got = os88_atof(fixed[i]);
        checks++;
        if (db(got) != db(want) && fails++ < 20)
            printf("FAIL atof(\"%s\") = %.17g want %.17g\n", fixed[i], got, want);
    }
    long atof_ulp = 0;
    for (int i = 0; i < 200000; i++) {
        int ip = (int)(rnd() % 100000), fpd = (int)(rnd() % 1000000);
        int ex = (int)(rnd() % 60) - 30;
        snprintf(s, sizeof s, "%s%d.%06de%d", (rnd() & 1) ? "-" : "", ip, fpd, ex);
        double want = strtod(s, NULL), got = os88_atof(s);
        int64_t diff = (int64_t)(db(got) - db(want));
        checks++;
        if (diff) atof_ulp++;
        if ((diff > 1 || diff < -1) && fails++ < 20)
            printf("FAIL atof(\"%s\") = %.17g want %.17g\n", s, got, want);
    }

    /* %f: DOOM's two float settings, then random modest values */
    for (int i = 0; i < 200000; i++) {
        double v = (i == 0) ? 2.0 : (i == 1) ? 0.65f :
                   (double)(int64_t)(rnd() % 2000000000) / (double)(1 + rnd() % 100000);
        if (rnd() & 1) v = -v;
        char want[64], got[64];
        snprintf(want, sizeof want, "%f", v);
        os88_fmt_double(got, v, 6);
        checks++;
        if (strcmp(want, got)) {
            /* half-up rounding vs exact-decimal rounding may differ on a
             * tie digit; accept only a difference in the last digit */
            size_t n = strlen(want);
            if (strlen(got) != n || strncmp(want, got, n - 1))
                if (fails++ < 20) printf("FAIL %%f %.17g: \"%s\" want \"%s\"\n", v, got, want);
        }
    }

    printf("t_doomfloat: %ld checks, %ld failures (atof off by 1 ulp: %ld of 200000)\n",
           checks, fails, atof_ulp);
    return fails ? 1 : 0;
}
