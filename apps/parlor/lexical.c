/* Lexical (§154). The window owns the local and cable games alike.
 * A remote player can inspect Help, but only the player on turn may edit. */
#define LEXICAL
#include "parlor.h"

static int link_port;
void lx_emit(int kind, unsigned char *data);
#include "lexrules.h"
#include "lexlink.h"
#include "lexui.h"

static void show(int full)
{
    geometry();
    if (os88_wm_clip_set(window)==0) {
        redraw=full;
        game_draw(full);
    }
}

void os88_paint(void *win)
{
    geometry();
    redraw=1;
    game_draw(1);
}

static void key(int ascii,int scan)
{
    int full, was;
    if (ascii>='a' && ascii<='z') ascii-=32;
    was=instructions;
    full=0;
    if (scan==60) {
        lx_close();
        game_new();
        full=1;
    } else if (scan==63 || scan==64 || scan==67) {
        instructions=0;
        lx_open(scan==67 ? 0 : scan-62,link_port);
        full=1;
    } else if (scan==68) {
        if (!net_mode) link_port=(link_port+1)%3;
    } else if (scan==59 || ascii=='?') {
        game_key(ascii,scan);
    } else if (instructions) {
        instructions=0;
    } else if (lx_canplay()) game_key(ascii,scan);
    show(full || was!=instructions);
}

void os88_onkey(int ascii,int scan,void *win)
{
    key(ascii,scan);
}

void os88_onclick(int x,int y,void *win)
{
    int slot;
    geometry();
    x-=origin.x;
    y=(y-origin.y)<<shift;
    if (x<0 || y<0 || x>=600 || y>=304) return;
    pressed=ui_hit(x,y);
    if (instructions && pressed!=6) {
        pressed=0;
        instructions=0;
        show(1);
        return;
    }
    if (pressed) {
        show(0);
        return;
    }
    if (!lx_canplay() || done) return;
    slot=ui_slot(x,y);
    if (slot>=0) pick_slot(slot);
    else if (x>=24 && x<384 && y>=16 && y<286)
        pick_cell(PITCH*(1+(y-16)/18)+1+(x-24)/24);
    else return;
    show(0);
}

void os88_onmouseup(int x,int y,void *win)
{
    static int scans[]={0,0,62,61,65,66,59,60,63,64,67,68};
    int i;
    if (!pressed) return;
    geometry();
    i=pressed;
    pressed=0;
    if (ui_hit(x-origin.x,(y-origin.y)<<shift)!=i) show(0);
    else key(i==1 ? 13 : 0,scans[i]);
}

void os88_ontimer(void *win)
{
    int state;
    state=lx_poll();
    if (state) show(state==2);
}

int os88_onclose(void *win)
{
    lx_close();
    return 1;
}

static struct os88_class lexical_class={
    OS88_CLASS_LEN,OS88_WF_OWNBG | OS88_WF_KEEPH,
    os88_t_paint,os88_t_onkey,os88_t_onclick,0,
    0,os88_t_onclose,os88_t_onmouseup,0,0,0,os88_t_ontimer,0,0
};
static int frames[]={602,323,602,323,602,171};

void *os88_main(void)
{
    int h,y;
    os88_video(&display);
    h=display.h<300 ? 171 : 323;
    y=(display.h-h)/2;
    if (y<20) y=20;
    /* Keep the client byte-aligned for the native planar blitter. */
    window=os88_wm_create(((display.w-600)/16)*8-1, y,602,h,
                          parlor_title,&lexical_class);
    if (window) {
        os88_wm_prefer(window,frames);
        game_new();
    }
    return window;
}
