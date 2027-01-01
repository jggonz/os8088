/* Star Hop §154.3. Every cell, including the wood behind it, is one
 * planar stamp. Its four phases place the centre at x+8, +10, +12 or +14. */
static void sh_cell(int q, int kind)
{
    int x;
    x = 208 + 14 * COL(q);
    sprite(15 + kind * 4 + ((x & 7) >> 1), (x - 8) & ~7, 8 + 16 * ROW(q));
}

/* Reuse the upper slopes by matching each lower row's x phase. */
static unsigned char sh_slopes[17] = {0,1,2,3,4,5,6,7,8,1,2,3,0,5,6,7,4};

static void sh_star(void)
{
    int x, y, i, left, right, id;

    for (y = 0; y < 288; y += 32) {
        for (x = 0; x <= 352; x += 64) {
            if (x > 64 && x < 320 && y >= 96 && y < 192) continue;
            sprite(76, x, y);
        }
        sprite(76, 352, y);
    }
    box(0, 0, 416, 4, 6);
    box(0, 284, 416, 4, 6);
    box(0, 0, 4, 288, 6);
    box(412, 0, 4, 288, 6);
    box(1, 1, 414, 2, 14);
    box(1, 285, 414, 2, 14);
    box(1, 1, 2, 286, 14);
    box(413, 1, 2, 286, 14);
    sprite(77, 0, 0);
    sprite(78, 392, 0);
    sprite(79, 0, 266);
    sprite(80, 392, 266);

    for (i = 0; i < 17; i++) {
        left = 208 - (widths[i]-1) * 14;
        right = 416-left;
        y = 8 + i*16;
        id = 81 + sh_slopes[i]*2;
        sprite(id, (left & ~7)-32, y);
        sprite(id+1, (right & ~7)+16, y);
        /* 28-pixel pitch leaves a byte of grain every other column. */
        for (x = (left & 4) ? left : left+28; x < right; x += 56)
            sprite(75, (x & ~7)+16, y);
    }
    for (i = 0; i < 2; i++) {
        x = i ? 274 : 10;
        box(x, 68, 132, 4, 6);
        box(x, 216, 132, 4, 6);
        box(x, 69, 132, 2, 14);
        box(x, 217, 132, 2, 14);
    }
    box(190, 4, 36, 4, 6);
    box(190, 280, 36, 4, 6);
    box(192, 5, 32, 2, 14);
    box(192, 281, 32, 2, 14);
}
