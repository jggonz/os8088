/* Checkers desktop, §154.2. Apply a button on release over the same
 * button, and distinguish a reset from a single change to the board. */
static int ck_redraw;
int ck_hit(int x,int y);

void os88_paint(void *win)
{
    geometry();
    ck_redraw=0;
    redraw=1;
    game_draw(1);
}

static void update_board(void)
{
    geometry();
    if (os88_wm_clip_set(window)==0) {
        redraw=ck_redraw;
        ck_redraw=0;
        game_draw(redraw);
    }
}

void os88_onkey(int ascii,int scan,void *win)
{
    if (ascii>='a' && ascii<='z') ascii-=32;
    game_key(ascii,scan);
    update_board();
}

void os88_onclick(int x,int y,void *win)
{
    geometry();
    x-=origin.x;
    y=(y-origin.y)<<shift;
    if (x<0 || x>=600 || y<0 || y>=304) return;
    pressed=ck_hit(x,y);
    if (!pressed) game_click(x,y);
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
    if (x>=0 && x<600 && y>=0 && y<304 && ck_hit(x,y)==i) game_click(x,y);
    update_board();
}

void os88_ontimer(void *win)
{
    game_tick();
    update_board();
}

static struct os88_class ck_class={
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
                          parlor_title,&ck_class);
    if (window) {
        os88_wm_prefer(window,frames);
        game_new();
    }
    return window;
}
