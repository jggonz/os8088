/* Save images: the scene image (XMASTREE-SPEC 10.2) and the settings image
 * (10.3). Explicit little-endian byte offsets, Fletcher-16, generation
 * compare modulo 65,536, and FULL validation before the live scene changes.
 * No OS call. The scene image is
 *   +0 'XMS1'  +4 dw version(1)  +6 dw length(whole image)  +8 dw generation
 *   +10 db room, tree, anchor, effects   +14 16 name bytes   +30 db count, 0
 *   +32 count x 8 item records (slot order, free slots skipped)  end dw sum
 * and the settings image
 *   +0 'XMC1'  +4 dw 1  +6 dw 28  +8 dw generation  +10 16 setting bytes  +26 dw sum */
#include "xt_scene.h"

XTByte xt_cfg[XT_CFG_LEN];
static XTWord xt_cocc[3];

XTWord xt_fletcher16(const XTByte *p, XTWord n)
{
    XTWord a = 0, b = 0;
    while (n--) {
        a = (XTWord)(a + *p++); if (a >= 255) a = (XTWord)(a - 255);
        b = (XTWord)(b + a); if (b >= 255) b = (XTWord)(b - 255);
    }
    return (XTWord)((b << 8) | a);
}

XTWord xt_img_gen(const XTByte *b) { return xt_rd16(b + 8); }
int xt_gen_newer(XTWord a, XTWord b) { return (XTInt)(XTWord)(a - b) > 0; }

void xt_item_unpack(XTWord s, const XTByte *r) { os88_memcpy(&xt_item[s], r, 8); }

XTWord xt_scene_encode(XTByte *b, XTWord cap, XTWord gen)
{
    XTWord len = (XTWord)(34 + 8 * (XTWord)xt_nitems), s, o, i;
    if (cap < len) return 0;
    b[0] = 'X'; b[1] = 'M'; b[2] = 'S'; b[3] = '1';
    xt_wr16(b + 4, 1); xt_wr16(b + 6, len); xt_wr16(b + 8, gen);
    b[10] = xt_room; b[11] = xt_tree; b[12] = xt_anchor; b[13] = xt_fx;
    for (i = 0; i < XT_NAME_LEN; i++) b[14 + i] = 0;
    for (i = 0; i < XT_NAME_LEN - 1 && xt_name[i]; i++) b[14 + i] = (XTByte)xt_name[i];
    b[30] = xt_nitems; b[31] = 0;
    o = 32;
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_item[s].def) { xt_item_pack(b + o, s); o = (XTWord)(o + 8); }
    xt_wr16(b + len - 2, xt_fletcher16(b, (XTWord)(len - 2)));
    return len;
}

/* Full validation, no side effect on the live scene. */
int xt_scene_check(const XTByte *b, XTWord len)
{
    XTWord n, ilen, i, j, x, y;
    const XTByte *r;
    XTDef *d;
    XTByte s, idx, fl, sm, nv, def;
    if (len < 10) return XT_E_SHORT;
    if (b[0] != 'X' || b[1] != 'M' || b[2] != 'S' || b[3] != '1') return XT_E_MAGIC;
    i = xt_rd16(b + 4);
    if (i > 1) return XT_E_NEWER;
    if (i < 1) return XT_E_VERSION;
    if (len < 34) return XT_E_SHORT;
    ilen = xt_rd16(b + 6);
    if (len < ilen) return XT_E_SHORT;
    if (len > ilen) return XT_E_LENGTH;
    n = b[30];
    if (n > XT_ITEMS_MAX) return XT_E_COUNT;
    if (ilen != (XTWord)(34 + 8 * n)) return XT_E_LENGTH;
    if (xt_rd16(b + ilen - 2) != xt_fletcher16(b, (XTWord)(ilen - 2))) return XT_E_SUM;
    if (b[10] < 1 || b[10] > 16 || b[11] < 1 || b[11] > 16 || b[12] > 2 || b[31]) return XT_E_ID;
    if ((b[13] & 0xF0) || XT_FX_LIGHTS(b[13]) == 3) return XT_E_ID;
    for (i = 0; i < XT_NAME_LEN && b[14 + i]; i++) if (b[14 + i] < 32 || b[14 + i] > 126) return XT_E_NAME;
    if (i == XT_NAME_LEN) return XT_E_NAME;
    xt_cocc[0] = xt_cocc[1] = xt_cocc[2] = 0;
    for (i = 0; i < n; i++) {
        r = b + 32 + 8 * i;
        def = r[0]; d = xt_def(def);
        if (!d) return XT_E_ITEM;
        fl = d->flags; sm = d->surf; nv = (XTByte)(d->nvar ? d->nvar : 1);
        if (r[1] >= nv || (r[6] & 8)) return XT_E_ITEM;
        s = (XTByte)(r[6] & 7); idx = (XTByte)(r[6] >> 4);
        if (!(sm & XT_SM(s))) return XT_E_ITEM;
        if (idx > (s == XT_S_TOPPER ? 1 : s == XT_S_DRAPE ? 4 : s == XT_S_STRING ? 3 : 0)) return XT_E_ITEM;
        x = xt_rd16(r + 2); y = xt_rd16(r + 4);
        if (s >= XT_S_TREE ? (x >= 240 || y >= 272) : (x >= XT_ROOM_W || y >= XT_ROOM_H)) return XT_E_ITEM;
        if (s >= XT_S_TOPPER) {
            if (xt_cocc[s - XT_S_TOPPER] & (XTWord)(1 << idx)) return XT_E_ITEM;
            xt_cocc[s - XT_S_TOPPER] |= (XTWord)(1 << idx);
        }
        if (fl & XT_DF_UNIQUE)
            for (j = 0; j < i; j++) if (b[32 + 8 * j] == def) return XT_E_ITEM;
    }
    return XT_E_OK;
}

/* Replace the live scene with a validated image. Nothing changes unless the
 * image passes AND its room and tree activate. */
int xt_scene_apply(const XTByte *b, XTWord len)
{
    XTWord i;
    int r = xt_scene_check(b, len);
    if (r) return r;
    r = xt_activate(b[10], b[11]);
    if (r) return r;
    for (i = 0; i < XT_ITEMS_MAX; i++) os88_memset(&xt_item[i], 0, sizeof(XTItem));
    for (i = 0; i < b[30]; i++) xt_item_unpack(i, b + 32 + 8 * i);
    xt_order_rebuild();
    for (i = 0; i < 9; i++) xt_renumber((XTByte)i, 0);        /* dense, unique seq per rank (a file may carry ties) */
    xt_anchor = (XTByte)(b[12] < xt_rm_b(XT_RM_NANCHOR) ? b[12] : 0);
    xt_fx = b[13];
    if ((xt_fx & XT_FX_FIRE) && !(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) xt_fx &= (XTByte)~XT_FX_FIRE;
    for (i = 0; i < XT_NAME_LEN; i++) xt_name[i] = (char)b[14 + i];
    xt_name[XT_NAME_LEN - 1] = 0;
    xt_hist_reset();
    xt_scr_kind = 0;
    xt_rev = 0; xt_saved_rev = 0;
    xt_dirty_all();
    return 0;
}

/* ------------------------------------------------------------ settings */
void xt_cfg_defaults(void)
{
    XTWord i;
    for (i = 0; i < XT_CFG_LEN; i++) xt_cfg[i] = 0;
    xt_cfg[XT_CFG_MUSIC] = 1; xt_cfg[XT_CFG_EFFECTS] = 1; xt_cfg[XT_CFG_SLOT] = 255;
}

XTWord xt_cfg_encode(XTByte *b, XTWord cap, XTWord gen)
{
    XTWord i;
    if (cap < XT_CFG_IMG_LEN) return 0;
    b[0] = 'X'; b[1] = 'M'; b[2] = 'C'; b[3] = '1';
    xt_wr16(b + 4, 1); xt_wr16(b + 6, XT_CFG_IMG_LEN); xt_wr16(b + 8, gen);
    for (i = 0; i < XT_CFG_LEN; i++) b[10 + i] = xt_cfg[i];
    xt_wr16(b + 26, xt_fletcher16(b, 26));
    return XT_CFG_IMG_LEN;
}

int xt_cfg_check(const XTByte *b, XTWord len)
{
    XTWord i;
    if (len < 10) return XT_E_SHORT;
    if (b[0] != 'X' || b[1] != 'M' || b[2] != 'C' || b[3] != '1') return XT_E_MAGIC;
    i = xt_rd16(b + 4);
    if (i > 1) return XT_E_NEWER;
    if (i < 1) return XT_E_VERSION;
    if (len < XT_CFG_IMG_LEN) return XT_E_SHORT;
    if (xt_rd16(b + 6) != XT_CFG_IMG_LEN || len != XT_CFG_IMG_LEN) return XT_E_LENGTH;
    if (xt_rd16(b + 26) != xt_fletcher16(b, 26)) return XT_E_SUM;
    if (b[10 + XT_CFG_ROUTE] > 4 || b[10 + XT_CFG_MUSIC] > 1 || b[10 + XT_CFG_EFFECTS] > 1 ||
        b[10 + XT_CFG_REPEAT] > 1 || b[10 + XT_CFG_SHUFFLE] > 1 || b[10 + XT_CFG_TRACK] > 127 ||
        b[10 + XT_CFG_QUALITY] > 3 || (b[10 + XT_CFG_SLOT] > 3 && b[10 + XT_CFG_SLOT] != 255))
        return XT_E_ID;
    if (b[10 + XT_CFG_MIDIMAP] > 1) return XT_E_ID;
    for (i = 9; i < XT_CFG_LEN; i++) if (b[10 + i]) return XT_E_ID;
    return XT_E_OK;
}

void xt_cfg_apply(const XTByte *b)
{
    XTWord i;
    for (i = 0; i < XT_CFG_LEN; i++) xt_cfg[i] = b[10 + i];
}
