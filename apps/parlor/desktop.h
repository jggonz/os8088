/* Included in each game. All pointers are offsets in the package. */
struct picture {
    unsigned char *bits;
    int width, height, plane;
};
extern struct picture pictures[];
extern char parlor_title[];
static struct os88_pt origin;
static struct os88_video display;
static struct os88_size content;
static int shift, mono, redraw, pressed;
static void *window;
#if !defined(LEXICAL) && !defined(CHECKERS)
static char status[5][23];
#endif

static int ink(int c)
{
    if (mono) return (c==7 || c>8) ? 15 : 0;
    return c;
}

void box(int x, int y, int w, int h, int color)
{
    os88_set_color(ink(color));
    os88_gfx_fill(origin.x+x, origin.y+(y>>shift), origin.x+x+w-1,
                  origin.y+((y+h)>>shift)-1);
}

void label(int x, int y, char *str, int fg, int bg)
{
    os88_font_run(origin.x+x, origin.y+(y>>shift), str, ink(fg), ink(bg));
}

/* Fallback for non-planar color, unaligned clips and small kernels.
 * Expand a scanline at a time, so even the banner costs only 96 B scratch. */
static unsigned char packed[176];
void parlor_row(unsigned char *bits, int step, int groups);
void parlor_fallback(int id, int x, int y)
{
    struct picture *p;
    unsigned char *src;
    int j,stride,step;
    p=&pictures[id+1];
    stride=p->width>>3;
    step=p->plane;
    src=p->bits;
    x+=origin.x;
    y=origin.y+(y>>shift);
    if (mono) {
        src+=step*(4+shift);
        step=0;
    }
    for (j=p->height>>shift; j; --j) {
        parlor_row(src,step,stride);
        os88_gfx_blit4(packed,stride*4,x,y++,p->width,1);
        src+=stride;
    }
}

void cue(int hz) { os88_snd_tone(hz,1,64); }
int later(int ticks) { return os88_wm_timer(window,ticks)==0; }
int rnd(int n) { return (unsigned)os88_rand() % n; }

/* Compare against the last visible text. Pad the previous tail on shrink. */
static char span[23];
int parlor_diff(char *old, char *s);
#if !defined(LEXICAL) && !defined(CHECKERS)
void line(int row, char *s)
{
    int a;
    a=parlor_diff(status[row],s);
    if (a>=0 && span[0])
        label(360+8*a,134+row*18+(shift?0:4),span,row?15:14,row?0:1);
}

static void control(int i)
{
    int x,down;
    char *s;
    down = pressed==i+1;
    x = 352 + i*64;
    s = i==0 ? "New" : (i==1 ? button1 : button2);
    box(x,224,64,32,0);
    box(x+2,226,60,28,down ? 8 : 15);
    box(x+4,228,58,26,down ? 15 : 8);
    box(x+4,228,56,24,down ? 0 : 7);
    label(x+32-os88_strlen(s)*4, shift ? 232 : 236,s,down?15:0,down?0:7);
}

#endif
static void geometry(void)
{
    os88_wm_content(window,&origin);
    os88_wm_display(window,&display);
    os88_wm_geom(window,&content);
    shift=content.h<256;
    mono=display.bpp<4;
}

#if !defined(LEXICAL) && !defined(CHECKERS)
static void panel(void)
{
    sprite(-1,352,0);
    box(352,132,192,20,1);
    box(352,152,192,72,0);
    control(0);
    control(1);
    control(2);
}

static void paint_game(int full)
{
    redraw=full;
    if (full) box(0,0,352,256,ground);
    game_draw(full);
}

void os88_paint(void *win)
{
    geometry();
    if (content.h>(256>>shift))
        box(0,256,544,(content.h<<shift)-256,ground);
    panel();
    paint_game(1);
}

static void changed(int full)
{
    geometry();
    if (os88_wm_clip_set(window)==0) paint_game(full);
}

static void restart(void)
{
    os88_wm_timer(window,0);
    game_new();
    changed(1);
}

void os88_onkey(int ascii,int scan,void *win)
{
    if (scan==60) { restart(); return; }
    if (ascii>='a' && ascii<='z') ascii-=32;
    game_key(ascii,scan);
    changed(0);
}

static int hit(int x,int y)
{
    if (y<224 || y>=256 || x<352 || x>=544) return 0;
    return 1+((x-352)>>6);
}

void os88_onclick(int x,int y,void *win)
{
    geometry();
    x-=origin.x;
    y=(y-origin.y)<<shift;
    pressed=hit(x,y);
    if (pressed) {
        if (!os88_wm_clip_set(win)) control(pressed-1);
    } else if (x>=0 && x<352 && y>=0 && y<256) {
        game_click(x,y);
        changed(0);
    }
}

void os88_onmouseup(int x,int y,void *win)
{
    int i;
    if (!pressed) return;
    geometry();
    i=pressed;
    pressed=0;
    if (!os88_wm_clip_set(win)) control(i-1);
    if (hit(x-origin.x,(y-origin.y)<<shift)!=i) return;
    if (i==1) restart();
    else {
        game_button(i-1);
        changed(0);
    }
}

void os88_ontimer(void *win)
{
    game_tick();
    changed(0);
}

static struct os88_class parlor_class={
    OS88_CLASS_LEN, OS88_WF_OWNBG | OS88_WF_KEEPH,
    os88_t_paint, os88_t_onkey, os88_t_onclick, 0,
    0,0,os88_t_onmouseup,0,0,0,os88_t_ontimer,0,0
};
static int frames[]={546,275,546,275,546,147};

void *os88_main(void)
{
    int h;
    os88_video(&display);
    h=display.h<300 ? 147 : 275;
    window=os88_wm_create((display.w-546)/2, (display.h-h)/2,546,h,
                          parlor_title,&parlor_class);
    if (window) {
        os88_wm_prefer(window,frames);
        game_new();
    }
    return window;
}
#endif
