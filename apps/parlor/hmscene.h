/* Hangman §155.5. The window manager may ask for a full repaint between
 * guesses. Rebuild in order, or draw just the new piece on a miss. */
static int hm_painted;
static int hm_part_x[6] = {200, 208, 184, 216, 192, 216};
static int hm_part_y[6] = {36, 50, 56, 56, 80, 80};

static void hm_scene(int full)
{
    if (full) {
        sprite(33, 8, 4);
        sprite(34, 184, 4);
        sprite(36, 184, 106);
        sprite(37, 248, 4);
    }
    if (full || misses < hm_painted) {
        sprite(35, 184, 36);
        hm_painted = 0;
    }
    while (hm_painted < misses) {
        sprite(38 + hm_painted, hm_part_x[hm_painted], hm_part_y[hm_painted]);
        hm_painted++;
    }
}
