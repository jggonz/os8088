/*
 * os88float.c - the floating-point runtime of DOOM32.BIN (SPEC.md 141.3.1).
 *
 * build32.py compiles every object with -mno-80387, so the compiler emits no
 * x87 instruction anywhere: each float or double operation becomes a call to
 * one of the compiler-rt helpers below (__addsf3, __extendsfdf2, ...). Each
 * helper picks its path AT THE CALL, the way apps/os88fp.inc does (84.7):
 *
 *   - os88_have_x87 set (OSAPI_CPU_INFO's CPU_F_X87, probed by the kernel at
 *     boot, 84.6): the coprocessor does the operation, holding the part only
 *     inside pushf/cli ... popf, because the kernel saves no x87 state across
 *     a task switch;
 *   - clear: integer IEEE-754 arithmetic, round to nearest even.
 *
 * So a 386SX or 486SX with an empty socket runs DOOM, and a 387 is used when
 * it is there. The two paths agree bit for bit on every float operation (an
 * 80-bit intermediate rounded once to 24 bits is correctly rounded for + - *
 * and /, since 64 >= 2*24 + 2) and on the exact double conversions and
 * compares. The helpers are COLD: DOOM's renderer and play code are fixed
 * point; floats appear only in config parsing and saving, the -timedemo
 * summary and the mouse-speed box.
 *
 * Also here: atof, fabs/floor/ceil, and os88_fmt_double for printf's %f.
 */
#include <stdint.h>

int os88_have_x87;

/* ---------------------------------------------------------------------------
 * The unpacked form: value = (-1)^sign * man * 2^(exp - 63), man normalised
 * so bit 63 is set. `sticky` records that bits below man were lost.
 * ------------------------------------------------------------------------- */
enum { C_ZERO, C_NUM, C_INF, C_NAN };

typedef struct {
    int      cls;
    int      sign;
    int      exp;
    int      sticky;
    uint64_t man;
} unp_t;

typedef struct {
    int prec;       /* significand bits, implicit bit included: 24 or 53 */
    int bias;       /* 127 or 1023 */
    int emax;       /* all-ones biased exponent: 255 or 2047 */
} fmt_t;

static const fmt_t F32 = { 24, 127, 255 };
static const fmt_t F64 = { 53, 1023, 2047 };

static int clz64(uint64_t v)
{
    int n = 0;
    if (!(v >> 32)) { n += 32; v <<= 32; }
    if (!(v >> 48)) { n += 16; v <<= 16; }
    if (!(v >> 56)) { n += 8;  v <<= 8;  }
    if (!(v >> 60)) { n += 4;  v <<= 4;  }
    if (!(v >> 62)) { n += 2;  v <<= 2;  }
    if (!(v >> 63)) { n += 1; }
    return n;
}

static void unp_norm(unp_t *u)
{
    if (!u->man) { u->cls = C_ZERO; return; }
    int s = clz64(u->man);
    u->man <<= s;
    u->exp -= s;
}

static unp_t unpack(uint64_t bits, const fmt_t *f)
{
    unp_t u;
    int fb = f->prec - 1;                               /* fraction bits */
    uint64_t frac = bits & ((1ULL << fb) - 1);
    int e = (int)((bits >> fb) & (uint64_t)f->emax);
    u.sign = (int)((bits >> (fb + (f->prec == 24 ? 8 : 11))) & 1);
    u.sticky = 0;
    u.exp = 0;
    u.man = 0;
    if (e == f->emax) {
        u.cls = frac ? C_NAN : C_INF;
        return u;
    }
    u.cls = C_NUM;
    if (e == 0) {
        if (!frac) { u.cls = C_ZERO; return u; }
        /* subnormal: frac * 2^(1 - bias - fb) */
        u.man = frac;
        u.exp = 1 - f->bias - fb + 63;
        unp_norm(&u);
        return u;
    }
    u.man = (frac | (1ULL << fb)) << (63 - fb);
    u.exp = e - f->bias;
    return u;
}

static uint64_t pack(const unp_t *u, const fmt_t *f)
{
    int fb = f->prec - 1;
    uint64_t sbit = (uint64_t)u->sign << (fb + (f->prec == 24 ? 8 : 11));
    if (u->cls == C_NAN)
        return sbit | ((uint64_t)f->emax << fb) | (1ULL << (fb - 1));
    if (u->cls == C_INF)
        return sbit | ((uint64_t)f->emax << fb);
    if (u->cls == C_ZERO)
        return sbit;

    int be = u->exp + f->bias;                          /* biased exponent */
    int shift = 64 - f->prec;                           /* bits rounded away */
    if (be <= 0)
        shift += 1 - be;                                /* subnormal */
    uint64_t m, rb, half;
    int sticky = u->sticky;
    if (shift >= 64) {
        /* everything is below the result's last place */
        m = 0;
        if (shift == 64) {
            rb = u->man;
            half = 1ULL << 63;
        } else {
            rb = 1;                                     /* non-zero, < half */
            half = 2;
        }
    } else {
        m = u->man >> shift;
        rb = u->man & ((1ULL << shift) - 1);
        half = 1ULL << (shift - 1);
    }
    if (sticky)
        rb |= 1;                                        /* lies strictly above */
    if (rb > half || (rb == half && (m & 1)))
        m++;

    if (be <= 0) {
        /* m may have carried into bit fb: then it IS the smallest normal,
         * and the exponent field of 1 comes from that bit. */
        return sbit | m;
    }
    if (m >> f->prec) {                                 /* 1.111.. rounded up */
        m >>= 1;
        be++;
    }
    if (be >= f->emax)
        return sbit | ((uint64_t)f->emax << fb);        /* overflow: inf */
    return sbit | ((uint64_t)be << fb) | (m & ((1ULL << fb) - 1));
}

/* shift right with sticky */
static uint64_t shr_st(uint64_t v, int n, int *sticky)
{
    if (n <= 0) return v;
    if (n >= 64) { if (v) *sticky = 1; return 0; }
    if (v & ((1ULL << n) - 1)) *sticky = 1;
    return v >> n;
}

static unp_t u_nan(void) { unp_t r = { C_NAN, 0, 0, 0, 0 }; return r; }

static unp_t u_add(unp_t a, unp_t b)
{
    if (a.cls == C_NAN || b.cls == C_NAN) return u_nan();
    if (a.cls == C_INF) {
        if (b.cls == C_INF && a.sign != b.sign) return u_nan();
        return a;
    }
    if (b.cls == C_INF) return b;
    if (a.cls == C_ZERO) {
        if (b.cls == C_ZERO) { a.sign = a.sign & b.sign; return a; }
        return b;
    }
    if (b.cls == C_ZERO) return a;

    /* |a| >= |b| */
    if (b.exp > a.exp || (b.exp == a.exp && b.man > a.man)) {
        unp_t t = a; a = b; b = t;
    }
    unp_t r = a;
    /* one bit of headroom for the carry of an addition; each side keeps
     * its own sticky, because lost bits of a ADD and lost bits of b
     * SUBTRACT when the signs differ */
    int sa = a.sticky, sb = b.sticky;
    uint64_t ma = shr_st(a.man, 1, &sa);
    uint64_t mb = shr_st(b.man, 1 + (a.exp - b.exp), &sb);
    r.exp = a.exp + 1;
    r.sticky = sa || sb;
    if (a.sign == b.sign) {
        r.man = ma + mb;                                /* < 2^64: both < 2^63 */
    } else {
        r.man = ma - mb;
        /* only b lost bits: the true difference lies strictly between
         * ma - mb - 1 and ma - mb, so take the lower and keep sticky */
        if (sb && !sa)
            r.man -= 1;
        if (!r.man) {
            r.cls = C_ZERO;
            r.sign = 0;                                 /* x - x = +0 */
            return r;
        }
    }
    unp_norm(&r);
    return r;
}

static unp_t u_mul(unp_t a, unp_t b)
{
    unp_t r = { C_NUM, a.sign ^ b.sign, 0, 0, 0 };
    if (a.cls == C_NAN || b.cls == C_NAN) return u_nan();
    if (a.cls == C_INF || b.cls == C_INF) {
        if (a.cls == C_ZERO || b.cls == C_ZERO) return u_nan();
        r.cls = C_INF;
        return r;
    }
    if (a.cls == C_ZERO || b.cls == C_ZERO) { r.cls = C_ZERO; return r; }

    uint64_t al = (uint32_t)a.man, ah = a.man >> 32;
    uint64_t bl = (uint32_t)b.man, bh = b.man >> 32;
    uint64_t ll = al * bl, lh = al * bh, hl = ah * bl, hh = ah * bh;
    uint64_t mid = (ll >> 32) + (uint32_t)lh + (uint32_t)hl;
    uint64_t lo = (mid << 32) | (uint32_t)ll;
    uint64_t hi = hh + (lh >> 32) + (hl >> 32) + (mid >> 32);
    r.exp = a.exp + b.exp;
    if (hi >> 63) {
        r.man = hi;
        r.sticky = lo != 0;
        r.exp += 1;
    } else {
        r.man = (hi << 1) | (lo >> 63);
        r.sticky = (lo << 1) != 0;
    }
    if (a.sticky || b.sticky) r.sticky = 1;
    return r;
}

static unp_t u_div(unp_t a, unp_t b)
{
    unp_t r = { C_NUM, a.sign ^ b.sign, 0, 0, 0 };
    if (a.cls == C_NAN || b.cls == C_NAN) return u_nan();
    if (a.cls == C_INF) {
        if (b.cls == C_INF) return u_nan();
        r.cls = C_INF;
        return r;
    }
    if (b.cls == C_INF) { r.cls = C_ZERO; return r; }
    if (b.cls == C_ZERO) {
        if (a.cls == C_ZERO) return u_nan();
        r.cls = C_INF;
        return r;
    }
    if (a.cls == C_ZERO) { r.cls = C_ZERO; return r; }

    uint64_t rem = a.man, q = 0;
    int rc = 0;
    if (a.man >= b.man) {
        r.exp = a.exp - b.exp;
    } else {
        r.exp = a.exp - b.exp - 1;
        rc = (int)(rem >> 63);
        rem <<= 1;
    }
    for (int i = 0; i < 64; i++) {
        q <<= 1;
        if (rc || rem >= b.man) {
            rem -= b.man;
            q |= 1;
        }
        rc = (int)(rem >> 63);
        rem <<= 1;
    }
    r.man = q;
    r.sticky = (rem != 0 || rc || a.sticky || b.sticky);
    return r;
}

static unp_t u_from_u64(uint64_t v, int sign)
{
    unp_t r = { C_NUM, sign, 63, 0, v };
    unp_norm(&r);
    return r;
}

/* truncate toward zero; *ovf set when |v| >= 2^63 */
static uint64_t u_to_u64(unp_t a, int *ovf)
{
    *ovf = 0;
    if (a.cls == C_ZERO) return 0;
    if (a.cls != C_NUM || a.exp > 63) { *ovf = 1; return 0; }
    if (a.exp < 0) return 0;
    return a.man >> (63 - a.exp);
}

/* ---------------------------------------------------------------------------
 * The coprocessor path. Every sequence is pushf/cli .. fwait .. popf (84.7)
 * and leaves the register stack as it found it. A double operation runs with
 * the precision control at 53 bits and puts the caller's control word back,
 * so it rounds once, like the integer path; a float operation needs no such
 * step, because rounding 64 bits to 24 is correctly rounded for + - * /.
 * The two paths can differ only in the last place of a SUBNORMAL result,
 * which the x87 rounds twice; nothing in DOOM computes one.
 * ------------------------------------------------------------------------- */
#if defined(__i386__)
#define X87_GUARD_IN   "pushfl\n\tcli\n\t"
#define X87_GUARD_OUT  "\n\tfwait\n\tpopfl"

static void x87_init(void)
{
    __asm__ volatile(X87_GUARD_IN "fninit" X87_GUARD_OUT ::: "memory", "cc");
}

#define X87_SF(name, op)                                                    \
    static uint32_t name(uint32_t a, uint32_t b)                            \
    {                                                                       \
        uint32_t r;                                                         \
        __asm__ volatile(X87_GUARD_IN "flds %1\n\t" op " %2\n\tfstps %0"     \
                         X87_GUARD_OUT                                      \
                         : "=m"(r) : "m"(a), "m"(b) : "memory", "cc");      \
        return r;                                                           \
    }

#define X87_DF(name, op)                                                    \
    static uint64_t name(uint64_t a, uint64_t b)                            \
    {                                                                       \
        uint64_t r;                                                         \
        uint16_t cw, cw53;                                                  \
        __asm__ volatile(X87_GUARD_IN                                       \
                         "fnstcw %1\n\t"                                    \
                         "movw %1, %%ax\n\t"                                \
                         "andw $0xFCFF, %%ax\n\t"                           \
                         "orw $0x0200, %%ax\n\t"                            \
                         "movw %%ax, %2\n\t"                                \
                         "fldcw %2\n\t"                                     \
                         "fldl %3\n\t" op " %4\n\tfstpl %0\n\t"             \
                         "fldcw %1"                                         \
                         X87_GUARD_OUT                                      \
                         : "=m"(r), "=m"(cw), "=m"(cw53)                    \
                         : "m"(a), "m"(b) : "eax", "memory", "cc");         \
        return r;                                                           \
    }
#else
/* a host build (the unit test) has no x87: these are never reached there */
static void x87_init(void) { }
#define X87_SF(name, op) \
    static uint32_t name(uint32_t a, uint32_t b) { (void)a; (void)b; return 0; }
#define X87_DF(name, op) \
    static uint64_t name(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
#endif

X87_SF(x87_addsf, "fadds")
X87_SF(x87_subsf, "fsubs")
X87_SF(x87_mulsf, "fmuls")
X87_SF(x87_divsf, "fdivs")
X87_DF(x87_adddf, "faddl")
X87_DF(x87_subdf, "fsubl")
X87_DF(x87_muldf, "fmull")
X87_DF(x87_divdf, "fdivl")

/* Called once by run_cmd(DOOM_CMD_INIT), before any float is touched. It
 * does not default to on: forgetting it leaves the integer path, which is
 * the safe direction to fail in (84.7). */
void os88_float_init(int have_x87)
{
    os88_have_x87 = have_x87 ? 1 : 0;
    if (os88_have_x87)
        x87_init();
}

/* ---------------------------------------------------------------------------
 * The compiler-rt helpers a -mno-80387 build calls. Floats travel as their
 * bit patterns (stack in, EAX out) and doubles as EDX:EAX, so uint32_t and
 * uint64_t are the same ABI as float and double here.
 * ------------------------------------------------------------------------- */
uint32_t __addsf3(uint32_t a, uint32_t b)
{
    if (os88_have_x87) return x87_addsf(a, b);
    unp_t r = u_add(unpack(a, &F32), unpack(b, &F32));
    return (uint32_t)pack(&r, &F32);
}

uint32_t __subsf3(uint32_t a, uint32_t b)
{
    if (os88_have_x87) return x87_subsf(a, b);
    unp_t r = u_add(unpack(a, &F32), unpack(b ^ 0x80000000u, &F32));
    return (uint32_t)pack(&r, &F32);
}

uint32_t __mulsf3(uint32_t a, uint32_t b)
{
    if (os88_have_x87) return x87_mulsf(a, b);
    unp_t r = u_mul(unpack(a, &F32), unpack(b, &F32));
    return (uint32_t)pack(&r, &F32);
}

uint32_t __divsf3(uint32_t a, uint32_t b)
{
    if (os88_have_x87) return x87_divsf(a, b);
    unp_t r = u_div(unpack(a, &F32), unpack(b, &F32));
    return (uint32_t)pack(&r, &F32);
}

uint64_t __adddf3(uint64_t a, uint64_t b)
{
    if (os88_have_x87) return x87_adddf(a, b);
    unp_t u = u_add(unpack(a, &F64), unpack(b, &F64));
    return pack(&u, &F64);
}

uint64_t __subdf3(uint64_t a, uint64_t b)
{
    if (os88_have_x87) return x87_subdf(a, b);
    unp_t u = u_add(unpack(a, &F64), unpack(b ^ 0x8000000000000000ULL, &F64));
    return pack(&u, &F64);
}

uint64_t __muldf3(uint64_t a, uint64_t b)
{
    if (os88_have_x87) return x87_muldf(a, b);
    unp_t u = u_mul(unpack(a, &F64), unpack(b, &F64));
    return pack(&u, &F64);
}

uint64_t __divdf3(uint64_t a, uint64_t b)
{
    if (os88_have_x87) return x87_divdf(a, b);
    unp_t u = u_div(unpack(a, &F64), unpack(b, &F64));
    return pack(&u, &F64);
}

/* Conversions between the formats and from integers are exact or rounded
 * once on both paths; the integer path is no slower than the coprocessor's
 * for these, so they do not dispatch. */
uint64_t __extendsfdf2(uint32_t a)
{
    unp_t u = unpack(a, &F32);
    return pack(&u, &F64);
}

uint32_t __truncdfsf2(uint64_t a)
{
    unp_t u = unpack(a, &F64);
    return (uint32_t)pack(&u, &F32);
}

uint32_t __floatsisf(int32_t a)
{
    if (!a) return 0;
    unp_t u = u_from_u64(a < 0 ? (uint64_t)(-(int64_t)a) : (uint64_t)a, a < 0);
    return (uint32_t)pack(&u, &F32);
}

uint32_t __floatunsisf(uint32_t a)
{
    if (!a) return 0;
    unp_t u = u_from_u64(a, 0);
    return (uint32_t)pack(&u, &F32);
}

uint64_t __floatsidf(int32_t a)
{
    if (!a) return 0;
    unp_t u = u_from_u64(a < 0 ? (uint64_t)(-(int64_t)a) : (uint64_t)a, a < 0);
    return pack(&u, &F64);
}

uint64_t __floatunsidf(uint32_t a)
{
    if (!a) return 0;
    unp_t u = u_from_u64(a, 0);
    return pack(&u, &F64);
}

/* Truncate toward zero; out of range gives 0x80000000, the value the x87's
 * FIST stores for an invalid operand, so both paths agree there too. */
static int32_t to_i32(unp_t u)
{
    int ovf;
    uint64_t m = u_to_u64(u, &ovf);
    if (u.cls == C_NAN || ovf) return (int32_t)0x80000000u;
    if (u.sign) {
        if (m > 0x80000000ULL) return (int32_t)0x80000000u;
        return (int32_t)(0 - (uint32_t)m);
    }
    if (m > 0x7FFFFFFFULL) return (int32_t)0x80000000u;
    return (int32_t)m;
}

int32_t __fixsfsi(uint32_t a) { return to_i32(unpack(a, &F32)); }
int32_t __fixdfsi(uint64_t a) { return to_i32(unpack(a, &F64)); }

uint32_t __fixunssfsi(uint32_t a)
{
    unp_t u = unpack(a, &F32);
    int ovf;
    uint64_t m = u_to_u64(u, &ovf);
    if (u.sign || ovf || m > 0xFFFFFFFFULL) return 0;
    return (uint32_t)m;
}

/* Comparisons: compiler-rt's convention. __lt/__le return < 0 / <= 0 when
 * true and 1 when unordered; __gt/__ge return > 0 / >= 0 when true and -1
 * when unordered; __eq/__ne return 0 when equal; __unord non-zero for NaN. */
static int cmp_bits(uint64_t a, uint64_t b, const fmt_t *f, int unord)
{
    int top = (f->prec == 24) ? 31 : 63;
    uint64_t smask = 1ULL << top;
    uint64_t mag = smask - 1;
    uint64_t inf = (uint64_t)f->emax << (f->prec - 1);
    if ((a & mag) > inf || (b & mag) > inf) return unord;
    if (!((a | b) & mag)) return 0;                     /* +0 == -0 */
    int sa = (int)(a >> top) & 1, sb = (int)(b >> top) & 1;
    if (sa != sb) return sa ? -1 : 1;
    if (a == b) return 0;
    int lt = sa ? ((a & mag) > (b & mag)) : ((a & mag) < (b & mag));
    return lt ? -1 : 1;
}

int __ltsf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, 1); }
int __lesf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, 1); }
int __eqsf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, 1); }
int __nesf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, 1); }
int __gtsf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, -1); }
int __gesf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, -1); }
int __unordsf2(uint32_t a, uint32_t b) { return cmp_bits(a, b, &F32, 2) == 2; }
int __ltdf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, 1); }
int __ledf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, 1); }
int __eqdf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, 1); }
int __nedf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, 1); }
int __gtdf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, -1); }
int __gedf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, -1); }
int __unorddf2(uint64_t a, uint64_t b) { return cmp_bits(a, b, &F64, 2) == 2; }

/* ---------------------------------------------------------------------------
 * <math.h> and <stdlib.h> pieces, on the bits (exact on both paths).
 * ------------------------------------------------------------------------- */
typedef union { double d; uint64_t u; } dbits_t;

double fabs(double x)
{
    dbits_t v; v.d = x;
    v.u &= ~0x8000000000000000ULL;
    return v.d;
}

/* round toward zero, on the bits */
static uint64_t trunc_bits(uint64_t u)
{
    int e = (int)((u >> 52) & 0x7FF) - 1023;
    if (e >= 52) return u;                              /* integral, inf, NaN */
    if (e < 0) return u & 0x8000000000000000ULL;        /* |x| < 1 -> +-0 */
    return u & ~((1ULL << (52 - e)) - 1);
}

static double from_bits(uint64_t u) { dbits_t v; v.u = u; return v.d; }

double floor(double x)
{
    dbits_t v; v.d = x;
    uint64_t t = trunc_bits(v.u);
    if (t != v.u && (v.u >> 63))                        /* negative, inexact */
        return from_bits(__subdf3(t, 0x3FF0000000000000ULL));
    return from_bits(t);
}

double ceil(double x)
{
    dbits_t v; v.d = x;
    uint64_t t = trunc_bits(v.u);
    if (t != v.u && !(v.u >> 63))                       /* positive, inexact */
        return from_bits(__adddf3(t, 0x3FF0000000000000ULL));
    return from_bits(t);
}

/* atof: [ws][+-]digits[.digits][e[+-]digits]. Up to 19 significant digits
 * are kept exactly; the decimal exponent is applied in the 64-bit unpacked
 * form and rounded ONCE into the double, so the result is within an ulp. */
double atof(const char *s)
{
    while (*s == ' ' || *s == '\t' || *s == '\n' || *s == '\r') s++;
    int neg = 0;
    if (*s == '+' || *s == '-') neg = (*s++ == '-');
    uint64_t d = 0;
    int nd = 0, dexp = 0, any = 0;
    for (; *s >= '0' && *s <= '9'; s++) {
        any = 1;
        if (nd < 19) { d = d * 10 + (uint64_t)(*s - '0'); if (d) nd++; }
        else dexp++;
    }
    if (*s == '.') {
        for (s++; *s >= '0' && *s <= '9'; s++) {
            any = 1;
            if (nd < 19) { d = d * 10 + (uint64_t)(*s - '0'); if (d) nd++; dexp--; }
        }
    }
    if (any && (*s == 'e' || *s == 'E')) {
        const char *p = s + 1;
        int eneg = 0, ev = 0, edig = 0;
        if (*p == '+' || *p == '-') eneg = (*p++ == '-');
        for (; *p >= '0' && *p <= '9'; p++) { edig = 1; if (ev < 10000) ev = ev * 10 + (*p - '0'); }
        if (edig) dexp += eneg ? -ev : ev;
    }
    if (!d) return from_bits(neg ? 0x8000000000000000ULL : 0);
    unp_t v = u_from_u64(d, neg);
    unp_t ten = u_from_u64(10, 0);
    if (dexp > 400) dexp = 400;
    if (dexp < -400) dexp = -400;
    while (dexp > 0) { v = u_mul(v, ten); dexp--; }
    while (dexp < 0) { v = u_div(v, ten); dexp++; }
    return from_bits(pack(&v, &F64));
}

/* printf %f: x with `prec` digits after the point (0..9), rounded to nearest,
 * into buf (>= 40 bytes). Returns the length. Values whose integer part
 * passes 2^63 print as "inf"-style overflow text rather than digits. */
int os88_fmt_double(char *buf, double x, int prec)
{
    dbits_t v; v.d = x;
    unp_t u = unpack(v.u, &F64);
    int n = 0;
    if (u.cls == C_NAN) { buf[0] = 'n'; buf[1] = 'a'; buf[2] = 'n'; buf[3] = 0; return 3; }
    if (u.sign && u.cls != C_ZERO) buf[n++] = '-';
    if (u.cls == C_INF) { buf[n++] = 'i'; buf[n++] = 'n'; buf[n++] = 'f'; buf[n] = 0; return n; }
    if (prec < 0) prec = 6;
    if (prec > 9) prec = 9;
    uint64_t scale = 1;
    for (int i = 0; i < prec; i++) scale *= 10;
    uint64_t q = 0;
    if (u.cls == C_NUM) {
        u.sign = 0;
        unp_t s = u_mul(u, u_from_u64(scale, 0));
        int ovf;
        /* round half up on the scaled value: add 0.5 then truncate */
        unp_t h = { C_NUM, 0, -1, 0, 1ULL << 63 };
        s = u_add(s, h);
        q = u_to_u64(s, &ovf);
        if (ovf) { buf[n++] = 'i'; buf[n++] = 'n'; buf[n++] = 'f'; buf[n] = 0; return n; }
    }
    uint64_t ip = q / scale, fp = q % scale;
    char tmp[24];
    int t = 0;
    do { tmp[t++] = (char)('0' + (int)(ip % 10)); ip /= 10; } while (ip);
    while (t) buf[n++] = tmp[--t];
    if (prec) {
        buf[n++] = '.';
        for (int i = prec - 1; i >= 0; i--) { buf[n + i] = (char)('0' + (int)(fp % 10)); fp /= 10; }
        n += prec;
    }
    buf[n] = 0;
    return n;
}
