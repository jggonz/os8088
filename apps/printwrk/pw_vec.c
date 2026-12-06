/* pw_vec.c - Resolution-independent PWV1 vector rasterizer & real SVG parser
 * for PrintWorks XT.
 *
 * All 64 built-in clipart items (PWVEC.BIN) AND user-imported .SVG files share
 * this single compact vector bytecode engine, rendering at full native screen
 * resolution (VGA/EGA/Hercules/CGA) and full 60/120 DPI Epson ESC/P + PBM
 * printer resolution with zero pixelation at any scale!
 *
 * All functions live in PRINTWRK.OVL (ovl_*) so resident RAM cost is zero.
 * #included by printwrk.c.
 */

/* PWV1 opcodes (normalized 0..255 coordinates inside object bounding box):
 *   0x00 PV_END
 *   0x01 PV_RECT  : u8 x1, y1, x2, y2, fill, edge       (fill/edge 0xFF = none)
 *   0x02 PV_ELL   : u8 cx, cy, rx, ry, fill, edge
 *   0x03 PV_LINE  : u8 x1, y1, x2, y2, col, thick
 *   0x04 PV_POLY  : u8 n, fill, edge, then n * (u8 x, u8 y)   (3 <= n <= 24)
 *   0x05 PV_PLINE : u8 n, col, thick, then n * (u8 x, u8 y)   (2 <= n <= 24)
 */
#define PV_END   0
#define PV_RECT  1
#define PV_ELL   2
#define PV_LINE  3
#define PV_POLY  4
#define PV_PLINE 5

#define PV_MAX_VERTS 24

/* Static scratch arrays (keeps 8086 stack frames tiny, < 40 bytes!) */
static int pv_vx[PV_MAX_VERTS];
static int pv_vy[PV_MAX_VERTS];
static int pv_xs[PV_MAX_VERTS];
static int pv_sy0, pv_sy1;
static int pv_dx, pv_dy, pv_dw, pv_dh;
static int pv_flip, pv_rot, pv_tint, pv_mono;

/* Per-color monochrome Bayer density level (matches pw_clipart.py MONO_LEVEL):
 * 0=white, 1=25% (pat 2), 2=50% (pat 1), 3=75% (pat 3), 4=solid black (pat 0). */
static const unsigned char pv_mono_lvl[16] = {
    4, 3, 2, 2, 3, 2, 3, 1,
    3, 2, 1, 1, 2, 0, 1, 0
};

/* Map a normalized 0..255 vector point (u, v) into destination pixels (ox, oy). */
static void ovl_pv_xform(int u, int v, int *ox, int *oy)
{
    int t;
    if (pv_flip & 1) u = 255 - u;
    if (pv_flip & 2) v = 255 - v;
    if (pv_rot == 1) { t = u; u = 255 - v; v = t; }
    else if (pv_rot == 2) { u = 255 - u; v = 255 - v; }
    else if (pv_rot == 3) { t = u; u = v; v = 255 - t; }
    *ox = pv_dx + pw_muldiv(u, pv_dw, 255);
    *oy = pv_dy + pw_muldiv(v, pv_dh, 255);
}

static int ovl_pv_col(int c)
{
    if (c == 0xFF || c == 13) return -1;
    c &= 15;
    if (pv_tint >= 0 && c != 0 && c != 15) return pv_tint;
    return c;
}

/* Draw one horizontal span [x1..x2] at row y in fill color c (handles mono stipple). */
static void ovl_pv_span(int x1, int x2, int y, int c)
{
    if (y < pv_sy0 || y > pv_sy1) return;
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (!pv_mono) {
        pw_rect_pat(x1, y, x2, y, c, -1, 0);
        return;
    }
    /* In 1bpp monochrome / printer mode: occlude with white first, then stipple */
    {
        int lvl;
        lvl = (int)pv_mono_lvl[c & 15];
        if (lvl == 0) {
            pw_rect_pat(x1, y, x2, y, 15, -1, 0);
        } else if (lvl >= 4) {
            pw_rect_pat(x1, y, x2, y, 0, -1, 0);
        } else {
            int pat;
            pat = (lvl == 1) ? 2 : (lvl == 2) ? 1 : 3;
            pw_rect_pat(x1, y, x2, y, 0, 15, pat);
        }
    }
}

/* Draw a filled rectangle [x1..x2, y1..y2] with monochrome stipple support. */
static void ovl_pv_fill_rect(int x1, int y1, int x2, int y2, int c)
{
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }
    if (y2 < pv_sy0 || y1 > pv_sy1) return;
    if (!pv_mono) {
        pw_rect_pat(x1, y1, x2, y2, c, -1, 0);
        return;
    }
    {
        int lvl;
        lvl = (int)pv_mono_lvl[c & 15];
        if (lvl == 0) {
            pw_rect_pat(x1, y1, x2, y2, 15, -1, 0);
        } else if (lvl >= 4) {
            pw_rect_pat(x1, y1, x2, y2, 0, -1, 0);
        } else {
            int pat;
            pat = (lvl == 1) ? 2 : (lvl == 2) ? 1 : 3;
            pw_rect_pat(x1, y1, x2, y2, 0, 15, pat);
        }
    }
}

static int ovl_pv_edge_col(int e)
{
    if (e < 0) return -1;
    if (!pv_mono) return e;
    return (e == 15) ? 15 : 0;
}

/* Scanline-filled + outlined polygon from pv_vx[0..n-1], pv_vy[0..n-1]. */
static void ovl_pv_draw_poly(int n, int fill, int edge)
{
    int i, j, y, ymin, ymax, nx;
    if (n < 3) return;
    ymin = pv_vy[0]; ymax = pv_vy[0];
    for (i = 1; i < n; i++) {
        if (pv_vy[i] < ymin) ymin = pv_vy[i];
        if (pv_vy[i] > ymax) ymax = pv_vy[i];
    }
    if (ymax < pv_sy0 || ymin > pv_sy1)
        return;

    if (fill >= 0) {
        int y0, y1;
        y0 = (ymin > pv_sy0) ? ymin : pv_sy0;
        y1 = (ymax < pv_sy1) ? ymax : pv_sy1;
        for (y = y0; y <= y1; y++) {
            nx = 0;
            for (i = 0; i < n; i++) {
                int ax, ay, bx, by;
                j = (i + 1 < n) ? (i + 1) : 0;
                ax = pv_vx[i]; ay = pv_vy[i];
                bx = pv_vx[j]; by = pv_vy[j];
                if (ay == by) continue;
                if (ay > by) {
                    int tx, ty;
                    tx = ax; ax = bx; bx = tx;
                    ty = ay; ay = by; by = ty;
                }
                if (y >= ay && y < by && nx < PV_MAX_VERTS) {
                    pv_xs[nx++] = ax + pw_muldiv(y - ay, bx - ax, by - ay);
                }
            }
            /* Insertion sort crossings */
            for (i = 1; i < nx; i++) {
                int key = pv_xs[i];
                j = i - 1;
                while (j >= 0 && pv_xs[j] > key) {
                    pv_xs[j + 1] = pv_xs[j];
                    j--;
                }
                pv_xs[j + 1] = key;
            }
            for (i = 0; i + 1 < nx; i += 2) {
                ovl_pv_span(pv_xs[i], pv_xs[i + 1], y, fill);
            }
        }
    }

    edge = ovl_pv_edge_col(edge);
    if (edge >= 0) {
        for (i = 0; i < n; i++) {
            j = (i + 1 < n) ? (i + 1) : 0;
            pw_line(pv_vx[i], pv_vy[i], pv_vx[j], pv_vy[j], edge, 1);
        }
    }
}

/* Render a PWV1 bytecode stream inside (dx, dy, dw, dh). */
static void ovl_vec_render(const unsigned char *s, int slen,
                           int dx, int dy, int dw, int dh,
                           int flip, int rot, int tint, int mono)
{
    int p;
    if (!s || slen <= 0 || dw < 2 || dh < 2)
        return;

    pw_strip_y(&pv_sy0, &pv_sy1);
    if (dy + dh < pv_sy0 || dy > pv_sy1)
        return;

    pv_dx = dx; pv_dy = dy; pv_dw = dw; pv_dh = dh;
    pv_flip = flip; pv_rot = rot & 3; pv_tint = tint; pv_mono = mono;

    p = 0;
    while (p < slen) {
        int op;
        op = (int)s[p++];
        if (op == PV_END) break;

        if (op == PV_RECT) {
            static int x1, y1, x2, y2;
            int fill, edge;
            if (p + 6 > slen) break;
            ovl_pv_xform((int)s[p], (int)s[p + 1], &x1, &y1);
            ovl_pv_xform((int)s[p + 2], (int)s[p + 3], &x2, &y2);
            fill = ovl_pv_col((int)s[p + 4]);
            edge = ovl_pv_col((int)s[p + 5]);
            p += 6;
            if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
            if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }
            if (y2 < pv_sy0 || y1 > pv_sy1) continue;
            if (fill >= 0) ovl_pv_fill_rect(x1, y1, x2, y2, fill);
            edge = ovl_pv_edge_col(edge);
            if (edge >= 0) {
                pw_line(x1, y1, x2, y1, edge, 1);
                pw_line(x1, y2, x2, y2, edge, 1);
                pw_line(x1, y1, x1, y2, edge, 1);
                pw_line(x2, y1, x2, y2, edge, 1);
            }
        } else if (op == PV_ELL) {
            static int cx, cy;
            int rx, ry, fill, edge;
            if (p + 6 > slen) break;
            ovl_pv_xform((int)s[p], (int)s[p + 1], &cx, &cy);
            if (pv_rot & 1) {
                rx = pw_muldiv((int)s[p + 3], pv_dw, 255);
                ry = pw_muldiv((int)s[p + 2], pv_dh, 255);
            } else {
                rx = pw_muldiv((int)s[p + 2], pv_dw, 255);
                ry = pw_muldiv((int)s[p + 3], pv_dh, 255);
            }
            fill = ovl_pv_col((int)s[p + 4]);
            edge = ovl_pv_col((int)s[p + 5]);
            p += 6;
            if (rx < 1) rx = 1;
            if (ry < 1) ry = 1;
            if (cy + ry < pv_sy0 || cy - ry > pv_sy1) continue;
            edge = ovl_pv_edge_col(edge);
            if (!pv_mono || fill < 0) {
                pw_ellipse(cx, cy, rx, ry, edge, fill, 0, 1);
            } else {
                int lvl;
                lvl = (int)pv_mono_lvl[fill & 15];
                if (lvl == 0) {
                    pw_ellipse(cx, cy, rx, ry, edge, 15, 0, 1);
                } else if (lvl >= 4) {
                    pw_ellipse(cx, cy, rx, ry, edge, 0, 0, 1);
                } else {
                    int pat;
                    pat = (lvl == 1) ? 2 : (lvl == 2) ? 1 : 3;
                    /* Occlude behind ellipse in white, then stipple + outline */
                    pw_ellipse(cx, cy, rx, ry, -1, 15, 0, 1);
                    pw_ellipse(cx, cy, rx, ry, edge, 0, pat, 1);
                }
            }
        } else if (op == PV_LINE) {
            static int x1, y1, x2, y2;
            int col, th;
            if (p + 6 > slen) break;
            ovl_pv_xform((int)s[p], (int)s[p + 1], &x1, &y1);
            ovl_pv_xform((int)s[p + 2], (int)s[p + 3], &x2, &y2);
            col = ovl_pv_edge_col(ovl_pv_col((int)s[p + 4]));
            th = (int)s[p + 5];
            p += 6;
            if (th < 1) th = 1;
            if (th > 4) th = 4;
            if ((y1 < pv_sy0 - th && y2 < pv_sy0 - th) ||
                (y1 > pv_sy1 + th && y2 > pv_sy1 + th))
                continue;
            if (col >= 0) pw_line(x1, y1, x2, y2, col, th);
        } else if (op == PV_POLY) {
            int n, fill, edge, i;
            if (p + 3 > slen) break;
            n = (int)s[p];
            fill = ovl_pv_col((int)s[p + 1]);
            edge = ovl_pv_col((int)s[p + 2]);
            p += 3;
            if (n < 3 || n > PV_MAX_VERTS || p + n * 2 > slen) break;
            for (i = 0; i < n; i++) {
                ovl_pv_xform((int)s[p], (int)s[p + 1], &pv_vx[i], &pv_vy[i]);
                p += 2;
            }
            ovl_pv_draw_poly(n, fill, edge);
        } else if (op == PV_PLINE) {
            int n, col, th, i;
            if (p + 3 > slen) break;
            n = (int)s[p];
            col = ovl_pv_edge_col(ovl_pv_col((int)s[p + 1]));
            th = (int)s[p + 2];
            p += 3;
            if (th < 1) th = 1;
            if (th > 4) th = 4;
            if (n < 2 || n > PV_MAX_VERTS || p + n * 2 > slen) break;
            for (i = 0; i < n; i++) {
                ovl_pv_xform((int)s[p], (int)s[p + 1], &pv_vx[i], &pv_vy[i]);
                p += 2;
            }
            if (col >= 0) {
                for (i = 0; i + 1 < n; i++)
                    pw_line(pv_vx[i], pv_vy[i], pv_vx[i + 1], pv_vy[i + 1], col, th);
            }
        } else {
            break;
        }
    }
}

/* ============================================================================
 * Real On-Guest SVG Parser (compiles .SVG XML -> compact PWV1 bytecode!)
 * Supports <svg viewBox/width/height>, <rect>, <circle>, <ellipse>, <line>,
 * <polygon>, <polyline>, <path d="M m L l H h V v Q q C c Z z">, fill,
 * stroke, stroke-width, inline style="", #RGB/#RRGGBB, and CSS named colors.
 * ============================================================================ */

static const unsigned char svg_ega_r[16] = {
    0, 0, 0, 0, 170, 170, 170, 170, 85, 85, 85, 85, 255, 255, 255, 255
};
static const unsigned char svg_ega_g[16] = {
    0, 0, 170, 170, 0, 0, 85, 170, 85, 85, 255, 255, 85, 85, 255, 255
};
static const unsigned char svg_ega_b[16] = {
    0, 170, 0, 170, 0, 170, 0, 170, 85, 255, 85, 255, 85, 255, 85, 255
};

static int ovl_svg_hex1(int ch)
{
    if (ch >= '0' && ch <= '9') return ch - '0';
    if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
    if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
    return -1;
}

static int ovl_svg_ci_eq(const char *a, const char *b)
{
    while (*a && *b) {
        int ca = (unsigned char)*a++;
        int cb = (unsigned char)*b++;
        if (ca >= 'A' && ca <= 'Z') ca += 32;
        if (cb >= 'A' && cb <= 'Z') cb += 32;
        if (ca != cb) return 0;
    }
    return (*a == 0 && *b == 0);
}

/* Map RGB (0..255) to nearest EGA 16-color index (skipping 13 = transparent). */
static int ovl_svg_rgb_ega(int r, int g, int b)
{
    int best, best_d, i;
    best = 0; best_d = 30000;
    for (i = 0; i < 16; i++) {
        int dr, dg, db, d;
        if (i == 13) continue;
        dr = (r - (int)svg_ega_r[i]) >> 2;
        dg = (g - (int)svg_ega_g[i]) >> 2;
        db = (b - (int)svg_ega_b[i]) >> 2;
        d = dr * dr + dg * dg + db * db;
        if (d < best_d) { best_d = d; best = i; }
    }
    return best;
}

/* Parse SVG color string -> 0..15 or 0xFF (none). */
static int ovl_svg_color(const char *v)
{
    while (*v == ' ' || *v == '\t') v++;
    if (!*v || ovl_svg_ci_eq(v, "none") || ovl_svg_ci_eq(v, "transparent"))
        return 0xFF;
    if (v[0] == '#') {
        int h1, h2, h3, h4, h5, h6;
        h1 = ovl_svg_hex1(v[1]); h2 = ovl_svg_hex1(v[2]); h3 = ovl_svg_hex1(v[3]);
        if (h1 >= 0 && h2 >= 0 && h3 >= 0) {
            h4 = ovl_svg_hex1(v[4]); h5 = ovl_svg_hex1(v[5]); h6 = ovl_svg_hex1(v[6]);
            if (h4 >= 0 && h5 >= 0 && h6 >= 0)
                return ovl_svg_rgb_ega(h1 * 16 + h2, h3 * 16 + h4, h5 * 16 + h6);
            return ovl_svg_rgb_ega(h1 * 17, h2 * 17, h3 * 17);
        }
    }
    if (ovl_svg_ci_eq(v, "black")) return 0;
    if (ovl_svg_ci_eq(v, "navy") || ovl_svg_ci_eq(v, "darkblue") || ovl_svg_ci_eq(v, "blue")) return 1;
    if (ovl_svg_ci_eq(v, "green") || ovl_svg_ci_eq(v, "darkgreen")) return 2;
    if (ovl_svg_ci_eq(v, "teal") || ovl_svg_ci_eq(v, "darkcyan")) return 3;
    if (ovl_svg_ci_eq(v, "darkred") || ovl_svg_ci_eq(v, "maroon") || ovl_svg_ci_eq(v, "crimson")) return 4;
    if (ovl_svg_ci_eq(v, "purple") || ovl_svg_ci_eq(v, "magenta")) return 5;
    if (ovl_svg_ci_eq(v, "brown") || ovl_svg_ci_eq(v, "orange") || ovl_svg_ci_eq(v, "saddlebrown")) return 6;
    if (ovl_svg_ci_eq(v, "silver") || ovl_svg_ci_eq(v, "lightgray") || ovl_svg_ci_eq(v, "lightgrey")) return 7;
    if (ovl_svg_ci_eq(v, "gray") || ovl_svg_ci_eq(v, "grey") || ovl_svg_ci_eq(v, "darkgray")) return 8;
    if (ovl_svg_ci_eq(v, "royalblue") || ovl_svg_ci_eq(v, "dodgerblue") || ovl_svg_ci_eq(v, "lightblue")) return 9;
    if (ovl_svg_ci_eq(v, "lime") || ovl_svg_ci_eq(v, "lightgreen")) return 10;
    if (ovl_svg_ci_eq(v, "cyan") || ovl_svg_ci_eq(v, "aqua")) return 11;
    if (ovl_svg_ci_eq(v, "red") || ovl_svg_ci_eq(v, "pink") || ovl_svg_ci_eq(v, "salmon")) return 12;
    if (ovl_svg_ci_eq(v, "yellow") || ovl_svg_ci_eq(v, "gold")) return 14;
    if (ovl_svg_ci_eq(v, "white")) return 15;
    return 0;
}

/* Parse fixed-point number (x10 tenths) from file-scope svg_np; advances svg_np. */
static const char *svg_np;

static int ovl_svg_num10(void)
{
    const char *p = svg_np;
    int neg, val, frac, got;
    while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n' || *p == ',') p++;
    neg = 0; val = 0; frac = 0; got = 0;
    if (*p == '-') { neg = 1; p++; }
    else if (*p == '+') p++;
    while (*p >= '0' && *p <= '9') {
        if (val < 3000) val = (((val << 2) + val) << 1) + (*p - '0');
        p++; got = 1;
    }
    if (*p == '.') {
        p++;
        if (*p >= '0' && *p <= '9') { frac = *p - '0'; p++; got = 1; }
        while (*p >= '0' && *p <= '9') p++;
    }
    /* Skip optional unit suffix (px, pt, %) */
    if (*p == 'p' && (p[1] == 'x' || p[1] == 't')) p += 2;
    else if (*p == '%') p++;
    svg_np = p;
    if (!got) return 0;
    val = (((val << 2) + val) << 1) + frac;
    return neg ? -val : val;
}

/* Extract attribute value `name="..."` (or inside style="...;name:...;") from tag [t0..t1]. */
static int ovl_svg_attr(const char *t0, const char *t1, const char *name, char *out, int cap)
{
    const char *p;
    int nlen;
    nlen = os88_strlen(name);
    p = t0;
    while (p < t1) {
        /* Advance to identifier */
        while (p < t1 && !((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') || *p == '-')) p++;
        if (p >= t1) break;
        {
            const char *id0 = p;
            int idlen;
            while (p < t1 && ((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
                              (*p >= '0' && *p <= '9') || *p == '-' || *p == ':'))
                p++;
            idlen = (int)(p - id0);
            while (p < t1 && (*p == ' ' || *p == '\t')) p++;
            if (p < t1 && *p == '=') {
                int q, k, match;
                p++;
                while (p < t1 && (*p == ' ' || *p == '\t')) p++;
                q = (*p == '"' || *p == '\'') ? *p++ : 0;
                match = (idlen == nlen);
                if (match) {
                    for (k = 0; k < nlen; k++) {
                        int a = id0[k], b = name[k];
                        if (a >= 'A' && a <= 'Z') a += 32;
                        if (b >= 'A' && b <= 'Z') b += 32;
                        if (a != b) { match = 0; break; }
                    }
                }
                k = 0;
                while (p < t1 && (q ? (*p != q) : (*p != ' ' && *p != '>' && *p != '/'))) {
                    if (match && k + 1 < cap) out[k++] = *p;
                    p++;
                }
                if (q && p < t1 && *p == q) p++;
                if (match) {
                    out[k] = 0;
                    return 1;
                }
            }
        }
    }
    /* Fallback: check inline style="prop:val;..." for fill/stroke */
    if (!ovl_svg_ci_eq(name, "style")) {
        static char stbuf[96];
        if (ovl_svg_attr(t0, t1, "style", stbuf, 96)) {
            const char *s = stbuf;
            while (*s) {
                const char *k0;
                int klen, m, k;
                while (*s == ' ' || *s == ';') s++;
                k0 = s;
                while (*s && *s != ':' && *s != ';') s++;
                klen = (int)(s - k0);
                while (klen > 0 && k0[klen - 1] == ' ') klen--;
                if (*s == ':') {
                    s++;
                    while (*s == ' ') s++;
                    m = (klen == nlen);
                    for (k = 0; m && k < nlen; k++) {
                        int a = k0[k], b = name[k];
                        if (a >= 'A' && a <= 'Z') a += 32;
                        if (b >= 'A' && b <= 'Z') b += 32;
                        if (a != b) m = 0;
                    }
                    k = 0;
                    while (*s && *s != ';') {
                        if (m && k + 1 < cap) out[k++] = *s;
                        s++;
                    }
                    if (m) {
                        while (k > 0 && out[k - 1] == ' ') k--;
                        out[k] = 0;
                        return 1;
                    }
                }
            }
        }
    }
    out[0] = 0;
    return 0;
}

/* SVG viewBox state (in tenths) */
static int svg_vx0, svg_vy0, svg_vw, svg_vh;

static int ovl_svg_ux(int x10)
{
    int u;
    u = pw_muldiv(x10 - svg_vx0, 255, svg_vw > 1 ? svg_vw : 1000);
    if (u < 0) u = 0;
    if (u > 255) u = 255;
    return u;
}

static int ovl_svg_uy(int y10)
{
    int v;
    v = pw_muldiv(y10 - svg_vy0, 255, svg_vh > 1 ? svg_vh : 1000);
    if (v < 0) v = 0;
    if (v > 255) v = 255;
    return v;
}

static int ovl_svg_uw(int w10)
{
    int u;
    if (w10 < 0) w10 = -w10;
    u = pw_muldiv(w10, 255, svg_vw > 1 ? svg_vw : 1000);
    if (u > 255) u = 255;
    return u;
}

static int ovl_svg_uh(int h10)
{
    int v;
    if (h10 < 0) h10 = -h10;
    v = pw_muldiv(h10, 255, svg_vh > 1 ? svg_vh : 1000);
    if (v > 255) v = 255;
    return v;
}

/* Emit polygon or polyline vertex list in pv_vx[0..nv-1]/pv_vy[0..nv-1] into out[]. */
static int ovl_svg_emit_pts(unsigned char *out, int opos, int cap,
                            int nv, int closed, int fill, int stroke, int th)
{
    int i;
    if (closed && nv >= 3) {
        if (opos + 4 + nv * 2 >= cap) return opos;
        out[opos++] = PV_POLY;
        out[opos++] = (unsigned char)nv;
        out[opos++] = (unsigned char)fill;
        out[opos++] = (unsigned char)stroke;
        for (i = 0; i < nv; i++) {
            out[opos++] = (unsigned char)pv_vx[i];
            out[opos++] = (unsigned char)pv_vy[i];
        }
    } else if (nv >= 2 && stroke != 0xFF) {
        if (opos + 4 + nv * 2 >= cap) return opos;
        out[opos++] = PV_PLINE;
        out[opos++] = (unsigned char)nv;
        out[opos++] = (unsigned char)stroke;
        out[opos++] = (unsigned char)th;
        for (i = 0; i < nv; i++) {
            out[opos++] = (unsigned char)pv_vx[i];
            out[opos++] = (unsigned char)pv_vy[i];
        }
    }
    return opos;
}

/* Parse SVG <path d="..."> into PWV1 ops (M/L/H/V/Q/C/Z, abs & rel). */
static int ovl_svg_path(const char *d, unsigned char *out, int opos, int cap,
                        int fill, int stroke, int th)
{
    int cmd, cx, cy, sx, sy, nv, closed;
    svg_np = d;
    cmd = 0; cx = 0; cy = 0; sx = 0; sy = 0; nv = 0; closed = 0;

    while (*svg_np) {
        while (*svg_np == ' ' || *svg_np == '\t' || *svg_np == '\r' || *svg_np == '\n' || *svg_np == ',') svg_np++;
        if (!*svg_np) break;
        if ((*svg_np >= 'A' && *svg_np <= 'Z') || (*svg_np >= 'a' && *svg_np <= 'z')) {
            cmd = *svg_np++;
        }
        if (cmd == 'Z' || cmd == 'z') {
            closed = 1;
            opos = ovl_svg_emit_pts(out, opos, cap, nv, 1, fill, stroke, th);
            nv = 0; closed = 0;
            cx = sx; cy = sy;
            cmd = 0;
            continue;
        }
        if (cmd == 'M' || cmd == 'm') {
            int nx, ny;
            if (nv >= 2)
                opos = ovl_svg_emit_pts(out, opos, cap, nv, 0, fill, stroke, th);
            nv = 0;
            nx = ovl_svg_num10();
            ny = ovl_svg_num10();
            if (cmd == 'm') { cx += nx; cy += ny; } else { cx = nx; cy = ny; }
            sx = cx; sy = cy;
            pv_vx[0] = ovl_svg_ux(cx);
            pv_vy[0] = ovl_svg_uy(cy);
            nv = 1;
            /* Subsequent coords after M/m are implicit L/l */
            cmd = (cmd == 'm') ? 'l' : 'L';
        } else if (cmd == 'L' || cmd == 'l') {
            int nx, ny;
            nx = ovl_svg_num10();
            ny = ovl_svg_num10();
            if (cmd == 'l') { cx += nx; cy += ny; } else { cx = nx; cy = ny; }
            if (nv < PV_MAX_VERTS) {
                pv_vx[nv] = ovl_svg_ux(cx);
                pv_vy[nv] = ovl_svg_uy(cy);
                nv++;
            }
        } else if (cmd == 'H' || cmd == 'h') {
            int nx = ovl_svg_num10();
            cx = (cmd == 'h') ? (cx + nx) : nx;
            if (nv < PV_MAX_VERTS) {
                pv_vx[nv] = ovl_svg_ux(cx);
                pv_vy[nv] = ovl_svg_uy(cy);
                nv++;
            }
        } else if (cmd == 'V' || cmd == 'v') {
            int ny = ovl_svg_num10();
            cy = (cmd == 'v') ? (cy + ny) : ny;
            if (nv < PV_MAX_VERTS) {
                pv_vx[nv] = ovl_svg_ux(cx);
                pv_vy[nv] = ovl_svg_uy(cy);
                nv++;
            }
        } else if (cmd == 'Q' || cmd == 'q') {
            /* Quadratic Bezier: 4 crisp linear segments using integer weights */
            int x1, y1, x2, y2, k;
            x1 = ovl_svg_num10(); y1 = ovl_svg_num10();
            x2 = ovl_svg_num10(); y2 = ovl_svg_num10();
            if (cmd == 'q') { x1 += cx; y1 += cy; x2 += cx; y2 += cy; }
            for (k = 1; k <= 4; k++) {
                int it, w0, w1, w2, bx, by;
                it = 4 - k;
                w0 = it * it; w1 = 2 * it * k; w2 = k * k;
                bx = (w0 * cx + w1 * x1 + w2 * x2 + 8) >> 4;
                by = (w0 * cy + w1 * y1 + w2 * y2 + 8) >> 4;
                if (nv < PV_MAX_VERTS) {
                    pv_vx[nv] = ovl_svg_ux(bx);
                    pv_vy[nv] = ovl_svg_uy(by);
                    nv++;
                }
            }
            cx = x2; cy = y2;
        } else if (cmd == 'C' || cmd == 'c') {
            /* Cubic Bezier: 4 crisp linear segments using exact integer weights (den=64) */
            int x1, y1, x2, y2, x3, y3, k;
            x1 = ovl_svg_num10(); y1 = ovl_svg_num10();
            x2 = ovl_svg_num10(); y2 = ovl_svg_num10();
            x3 = ovl_svg_num10(); y3 = ovl_svg_num10();
            if (cmd == 'c') {
                x1 += cx; y1 += cy; x2 += cx; y2 += cy; x3 += cx; y3 += cy;
            }
            for (k = 1; k <= 4; k++) {
                int it, w0, w1, w2, w3, bx, by;
                it = 4 - k;
                w0 = it * it * it;
                w1 = 3 * it * it * k;
                w2 = 3 * it * k * k;
                w3 = k * k * k;
                bx = pw_muldiv(w0, cx, 64) + pw_muldiv(w1, x1, 64)
                   + pw_muldiv(w2, x2, 64) + pw_muldiv(w3, x3, 64);
                by = pw_muldiv(w0, cy, 64) + pw_muldiv(w1, y1, 64)
                   + pw_muldiv(w2, y2, 64) + pw_muldiv(w3, y3, 64);
                if (nv < PV_MAX_VERTS) {
                    pv_vx[nv] = ovl_svg_ux(bx);
                    pv_vy[nv] = ovl_svg_uy(by);
                    nv++;
                }
            }
            cx = x3; cy = y3;
        } else {
            /* Skip unknown command token */
            while (*svg_np && *svg_np != ' ' && *svg_np != ',' &&
                   !((*svg_np >= 'A' && *svg_np <= 'Z') || (*svg_np >= 'a' && *svg_np <= 'z')))
                svg_np++;
        }
    }
    if (nv >= 2)
        opos = ovl_svg_emit_pts(out, opos, cap, nv, closed || (fill != 0xFF && nv >= 3),
                                fill, stroke, th);
    return opos;
}

/* Parse a complete UTF-8/ASCII SVG document into compact PWV1 bytecode.
 * Returns compiled byte length (> 1 on success), or 0 if invalid/empty.
 */
static int ovl_svg_parse(const char *xml, int xlen, unsigned char *out, int cap)
{
    static char abuf[160];
    static char tag[16];
    const char *p, *end;
    int opos, has_svg;

    if (!xml || xlen < 10 || !out || cap < 8)
        return 0;

    svg_vx0 = 0; svg_vy0 = 0; svg_vw = 1000; svg_vh = 1000;
    opos = 0; has_svg = 0;
    p = xml;
    end = xml + xlen;

    while (p < end && opos + 8 < cap) {
        const char *t0, *t1;
        int tl, fill, stroke, th;
        while (p < end && *p != '<') p++;
        if (p >= end) break;
        p++; /* skip '<' */
        if (p >= end) break;
        /* Skip comments, XML decls, closing tags */
        if (*p == '!' || *p == '?' || *p == '/') {
            while (p < end && *p != '>') p++;
            if (p < end) p++;
            continue;
        }
        /* Read tag name */
        tl = 0;
        while (p < end && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n' &&
               *p != '/' && *p != '>') {
            if (tl < 15) {
                int ch = *p;
                if (ch >= 'A' && ch <= 'Z') ch += 32;
                tag[tl++] = (char)ch;
            }
            p++;
        }
        tag[tl] = 0;
        t0 = p;
        while (p < end && *p != '>') p++;
        t1 = p;
        if (p < end) p++;

        if (ovl_svg_ci_eq(tag, "svg")) {
            has_svg = 1;
            if (ovl_svg_attr(t0, t1, "viewBox", abuf, 160)) {
                svg_np = abuf;
                svg_vx0 = ovl_svg_num10();
                svg_vy0 = ovl_svg_num10();
                svg_vw  = ovl_svg_num10();
                svg_vh  = ovl_svg_num10();
            } else {
                if (ovl_svg_attr(t0, t1, "width", abuf, 40)) {
                    svg_np = abuf;
                    svg_vw = ovl_svg_num10();
                }
                if (ovl_svg_attr(t0, t1, "height", abuf, 40)) {
                    svg_np = abuf;
                    svg_vh = ovl_svg_num10();
                }
            }
            if (svg_vw < 10) svg_vw = 1000;
            if (svg_vh < 10) svg_vh = 1000;
            continue;
        }

        /* Common fill/stroke/stroke-width attributes */
        fill = 0; /* SVG default fill is black */
        stroke = 0xFF;
        th = 1;
        if (ovl_svg_attr(t0, t1, "fill", abuf, 40))
            fill = ovl_svg_color(abuf);
        if (ovl_svg_attr(t0, t1, "stroke", abuf, 40))
            stroke = ovl_svg_color(abuf);
        if (ovl_svg_attr(t0, t1, "stroke-width", abuf, 24)) {
            svg_np = abuf;
            th = (ovl_svg_num10() + 5) / 10;
            if (th < 1) th = 1;
            if (th > 4) th = 4;
        }

        if (ovl_svg_ci_eq(tag, "rect")) {
            int rx, ry, rw, rh;
            rx = 0; ry = 0; rw = 0; rh = 0;
            if (ovl_svg_attr(t0, t1, "x", abuf, 24)) { svg_np = abuf; rx = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "y", abuf, 24)) { svg_np = abuf; ry = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "width", abuf, 24)) { svg_np = abuf; rw = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "height", abuf, 24)) { svg_np = abuf; rh = ovl_svg_num10(); }
            if (rw > 0 && rh > 0 && opos + 8 < cap) {
                out[opos++] = PV_RECT;
                out[opos++] = (unsigned char)ovl_svg_ux(rx);
                out[opos++] = (unsigned char)ovl_svg_uy(ry);
                out[opos++] = (unsigned char)ovl_svg_ux(rx + rw);
                out[opos++] = (unsigned char)ovl_svg_uy(ry + rh);
                out[opos++] = (unsigned char)fill;
                out[opos++] = (unsigned char)stroke;
            }
        } else if (ovl_svg_ci_eq(tag, "circle") || ovl_svg_ci_eq(tag, "ellipse")) {
            int cx, cy, rx, ry;
            cx = 0; cy = 0; rx = 0; ry = 0;
            if (ovl_svg_attr(t0, t1, "cx", abuf, 24)) { svg_np = abuf; cx = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "cy", abuf, 24)) { svg_np = abuf; cy = ovl_svg_num10(); }
            if (ovl_svg_ci_eq(tag, "circle")) {
                if (ovl_svg_attr(t0, t1, "r", abuf, 24)) { svg_np = abuf; rx = ry = ovl_svg_num10(); }
            } else {
                if (ovl_svg_attr(t0, t1, "rx", abuf, 24)) { svg_np = abuf; rx = ovl_svg_num10(); }
                if (ovl_svg_attr(t0, t1, "ry", abuf, 24)) { svg_np = abuf; ry = ovl_svg_num10(); }
            }
            if (rx > 0 && ry > 0 && opos + 8 < cap) {
                out[opos++] = PV_ELL;
                out[opos++] = (unsigned char)ovl_svg_ux(cx);
                out[opos++] = (unsigned char)ovl_svg_uy(cy);
                out[opos++] = (unsigned char)ovl_svg_uw(rx);
                out[opos++] = (unsigned char)ovl_svg_uh(ry);
                out[opos++] = (unsigned char)fill;
                out[opos++] = (unsigned char)stroke;
            }
        } else if (ovl_svg_ci_eq(tag, "line")) {
            int x1, y1, x2, y2;
            x1 = 0; y1 = 0; x2 = 0; y2 = 0;
            if (ovl_svg_attr(t0, t1, "x1", abuf, 24)) { svg_np = abuf; x1 = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "y1", abuf, 24)) { svg_np = abuf; y1 = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "x2", abuf, 24)) { svg_np = abuf; x2 = ovl_svg_num10(); }
            if (ovl_svg_attr(t0, t1, "y2", abuf, 24)) { svg_np = abuf; y2 = ovl_svg_num10(); }
            if (stroke == 0xFF) stroke = 0;
            if (opos + 8 < cap) {
                out[opos++] = PV_LINE;
                out[opos++] = (unsigned char)ovl_svg_ux(x1);
                out[opos++] = (unsigned char)ovl_svg_uy(y1);
                out[opos++] = (unsigned char)ovl_svg_ux(x2);
                out[opos++] = (unsigned char)ovl_svg_uy(y2);
                out[opos++] = (unsigned char)stroke;
                out[opos++] = (unsigned char)th;
            }
        } else if (ovl_svg_ci_eq(tag, "polygon") || ovl_svg_ci_eq(tag, "polyline")) {
            int closed = ovl_svg_ci_eq(tag, "polygon");
            if (ovl_svg_attr(t0, t1, "points", abuf, 160)) {
                int nv = 0;
                svg_np = abuf;
                while (*svg_np && nv < PV_MAX_VERTS) {
                    int px, py;
                    while (*svg_np == ' ' || *svg_np == '\t' || *svg_np == '\r' || *svg_np == '\n' || *svg_np == ',') svg_np++;
                    if (!*svg_np) break;
                    px = ovl_svg_num10();
                    py = ovl_svg_num10();
                    pv_vx[nv] = ovl_svg_ux(px);
                    pv_vy[nv] = ovl_svg_uy(py);
                    nv++;
                }
                opos = ovl_svg_emit_pts(out, opos, cap, nv, closed, fill, stroke, th);
            }
        } else if (ovl_svg_ci_eq(tag, "path")) {
            if (ovl_svg_attr(t0, t1, "d", abuf, 160)) {
                opos = ovl_svg_path(abuf, out, opos, cap, fill, stroke, th);
            }
        }
    }

    if (!has_svg || opos == 0)
        return 0;
    out[opos++] = PV_END;
    return opos;
}
