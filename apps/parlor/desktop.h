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
static char status[5][23];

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
static void unpack(struct picture *p, int x, int y)
{
    int i,j,k,b,stride,step;
    unsigned char *s;
    stride=p->width>>3;
    step=p->plane;
    s=p->bits;
    for (j=0;j<p->height;++j) {
        for (i=0;i<stride;++i) {
            for (k=0;k<4;++k) {
                b = 0;
                if (mono) {
                    b = (s[step*4] >> (6-2*k)) & 3;
                    b = (b&1 ? 15 : 0) | (b&2 ? 240 : 0);
                } else {
                    int mask, plane;
                    mask = 128 >> (k+k);
                    for (plane=3;plane>=0;--plane) {
                        b <<= 1;
                        if (s[plane*step]&mask) b |= 16;
                        if (s[plane*step]&(mask>>1)) b |= 1;
                    }
                }
                packed[4*i+k]=b;
            }
            ++s;
        }
        if (!shift || !(j&1))
            os88_gfx_blit4(packed, stride*4, x, y++, p->width, 1);
    }
}

void sprite(int id, int x, int y)
{
    struct picture *p;
    int w,h,step;
    p=&pictures[id+1];             /* banner is the leading entry */
    x+=origin.x;
    y=origin.y+(y>>shift);
    w=p->width;
    h=p->height>>shift;
    step=p->plane;
    if (mono) {
        if (!os88_gfx_blit1(p->bits+step*(4+shift),w>>3,x,y,w,h)) return;
    } else if (!os88_gfx_blitp(p->bits,step|0x4000,w>>3,x,y,w,h)) return;
    unpack(p,x,y);
}

void cue(int hz) { os88_snd_tone(hz,1,64); }
int later(int ticks) { return os88_wm_timer(window,ticks)==0; }
int rnd(int n) { return (unsigned)os88_rand() % n; }

/* Compare against the last visible text. Pad the previous tail on shrink. */
void line(int row, char *s)
{
    int a,b,n;
    char *old;
    old=status[row];
    a=0;
    if (!redraw) {
        while (a<22 && s[a] && s[a]==old[a]) ++a;
        if (a==22 || (!s[a] && !old[a])) return;
    }
    n=a;
    while (n<22 && s[n]) { old[n]=s[n]; ++n; }
    b=n;
    while (b<22 && old[b]) old[b++]=' ';
    old[b]=0;
    label(360+8*a,134+row*18+(shift?0:4),old+a,row?15:14,row?0:1);
    old[n]=0;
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

static void geometry(void)
{
    os88_wm_content(window,&origin);
    os88_wm_display(window,&display);
    os88_wm_geom(window,&content);
    shift=content.h<256;
    mono=display.bpp<4;
}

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
