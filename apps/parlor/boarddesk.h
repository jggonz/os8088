/* Wide board windows, §155.2–5. Apply a button on release over the same
 * button, and distinguish a reset from a single change to the board. */
static int board_redraw;
int board_hit(int x,int y);
#if defined(STARHOP) || defined(REEFLINE) || defined(HANGMAN)
static void board_key(int ascii,int scan);
static void board_click(int x,int y);
static void board_tick(void);
#else
#define board_key game_key
#define board_click game_click
#define board_tick game_tick
#endif

void os88_paint(void *win)
{
    geometry();
    board_redraw=0;
    redraw=1;
    game_draw(1);
}

static void update_board(void)
{
    geometry();
    if (os88_wm_clip_set(window)==0) {
        redraw=board_redraw;
        board_redraw=0;
        game_draw(redraw);
    }
}

void os88_onkey(int ascii,int scan,void *win)
{
    if (ascii>='a' && ascii<='z') ascii-=32;
    board_key(ascii,scan);
    update_board();
}

void os88_onclick(int x,int y,void *win)
{
    geometry();
    x-=origin.x;
    y=(y-origin.y)<<shift;
    if (x<0 || x>=600 || y<0 || y>=304) return;
    pressed=board_hit(x,y);
    if (!pressed) board_click(x,y);
    update_board();
}

void os88_onmouseup(int x,int y,void *win)
{
    int i;
    if (!pressed) return;
    geometry();
    x-=origin.x;
    y=(y-origin.y)<<shift;
    i=pressed;
    pressed=0;
    if (x>=0 && x<600 && y>=0 && y<304 && board_hit(x,y)==i) board_click(x,y);
    update_board();
}

void os88_ontimer(void *win)
{
    board_tick();
    update_board();
}

static struct os88_class board_class={
    OS88_CLASS_LEN,OS88_WF_OWNBG | OS88_WF_KEEPH,
    os88_t_paint,os88_t_onkey,os88_t_onclick,0,
    0,0,os88_t_onmouseup,0,0,0,os88_t_ontimer,0,0
};
static int frames[]={602,323,602,323,602,171};

void *os88_main(void)
{
    int h,y;
    os88_video(&display);
    h=display.h<300 ? 171 : 323;
    y=(display.h-h)/2;
    if (y<20) y=20;
    window=os88_wm_create(((display.w-600)/16)*8-1,y,602,h,
                          parlor_title,&board_class);
    if (window) {
        os88_wm_prefer(window,frames);
        game_new();
    }
    return window;
}
