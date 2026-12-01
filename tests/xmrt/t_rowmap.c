/* t_rowmap.c - XMASTREE-SPEC 3.3: the PRODUCTION row map builder
 * (apps/xmastree/xt_layout.c, built with XT_HOST and 16-bit word types)
 * against the formula computed independently in 32-bit host arithmetic,
 * for every R the shipped displays use and every R from 1 to 336.
 * Runtime lane. Build: see tests/xmrt/run.sh. */
#include <stdint.h>
#include <stdio.h>
#define XT_HOST
#define XT_ROOM_W 448
#define XT_ROOM_H 336
#include "../../apps/xmastree/xt_layout.c"

static int fails;
static void check(int ok, const char *what, int r, int d)
{
    if (!ok) { if (fails < 20) printf("FAIL R=%d d=%d: %s\n", r, d, what); fails++; }
}

/* the formula as written, in wide host integers */
static int ref[XT_ROOM_H];
static void formula(int r)
{
    int d, t, s;
    for (d = 0; d < r; d++) {
        t = (d * 672 + 336) / (2 * r);
        if ((t & 1) == (d & 1)) s = t;
        else {
            s = t + 1;
            if (s > 335 || (d && s <= ref[d - 1])) s = t - 1;
        }
        ref[d] = s;
    }
}

static void one(int r, int strict)
{
    int d, row, first;
    xt_rowmap_build((XTWord)r);
    formula(r);
    check(xt_rows == r, "xt_rows", r, -1);
    for (d = 0; d < r; d++) {
        check(xt_rowmap[d] == ref[d], "map != formula", r, d);
        if (strict) {
            check((xt_rowmap[d] & 1) == (d & 1), "parity", r, d);
            check(xt_rowmap[d] <= 335, "range", r, d);
            if (d) check(xt_rowmap[d] > xt_rowmap[d - 1], "increasing", r, d);
        }
    }
    for (row = 0; row <= XT_ROOM_H; row++) {
        first = r;
        for (d = 0; d < r; d++) if (ref[d] >= row) { first = d; break; }
        check(xt_rowinv[row] == first, "inverse", r, row);
    }
}

int main(void)
{
    static const int used[] = {336, 245, 217, 140};
    int i, r;
    XTInt d1, d2;
    static XTInt sd1, sd2;
    (void)d1; (void)d2;
    for (i = 0; i < 4; i++) one(used[i], 1);
    /* parity/monotonicity hold for every R >= 168 (a step of at least 2 is
     * never forced below 336/R >= 2 rows of slack); the formula match holds
     * for every R */
    /* the formula keeps parity and strictly increases for every R except
     * an odd R >= 253 (the last row folds back: a spec defect reported to
     * the lead); xt_rows_for() never answers one of those */
    for (r = 1; r <= 336; r++) one(r, !(r >= 253 && (r & 1)));
    for (r = 200; r <= 800; r++) {
        XTWord rr = xt_rows_for(640, (XTWord)r);
        check(!(rr >= 253 && (rr & 1)), "xt_rows_for answered a bad R", rr, r);
    }
    check(xt_rows_for(640, 480) == 336, "VGA R", 336, 0);
    check(xt_rows_for(640, 350) == 245, "EGA R", 245, 0);
    check(xt_rows_for(720, 348) == 217, "Hercules R", 217, 0);
    check(xt_rows_for(640, 200) == 140, "CGA R", 140, 0);
    check(xt_rows_for(800, 600) == 336, "VESA 800 R", 336, 0);
    check(xt_rows_for(1024, 768) == 336, "VESA 1024 R", 336, 0);
    xt_rowmap_build(140);
    check(xt_rows_of(0, 335, &sd1, &sd2) && sd1 == 0 && sd2 == 139, "rows_of whole", 140, 0);
    check(!xt_rows_of(1, 1, &sd1, &sd2) || xt_rowmap[sd1] == 1, "rows_of thin", 140, 1);
    check(!xt_rows_of(20, 10, &sd1, &sd2), "rows_of empty", 140, 2);
    if (fails) { printf("t_rowmap: %d failure(s)\n", fails); return 1; }
    printf("t_rowmap: ok (R = 336, 245, 217, 140 strict; 1..336 against the formula)\n");
    return 0;
}
