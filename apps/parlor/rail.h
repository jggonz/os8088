/* Shared controls for the Star Hop and Reef Line boards. */
extern int rail_buttons;

static void rail_text(int x,int y,char *s,int fg,int bg)
{
    label(x,y+(shift || y>=288 ? 0 : 4),s,fg,bg);
}

static void rail_frame(int x,int y,int w,int h)
{
    box(x+2,y,w-4,2,14);
    box(x,y+2,2,h-4,14);
    box(x+w-2,y+2,2,h-4,14);
    box(x+2,y+h-2,w-4,2,mono ? 15 : 6);
}

static void rail_button(int id,int action)
{
    int x,w,y,bg,down;
#ifdef HANGMAN
    static char *key[]={"F1","F2","F3","F4","F5"};
    static char *name[]={"Help","New","Save","Load","Duel"};
    static char *secondary[]={"Hint","Solve"};
#else
    static char *secondary[]={"Undo","Hint"};
    static char *key[]={"F1","F2","F3","F4"," M"};
    static char *name[]={"Help","New","Save","Load","Mode"};
#endif
    down=pressed==id;
    if (id>=4) {
        x=((id-4)<<6)+((id-4)<<5);
        box(x,288,id==8 ? 216 : 96,16,0);
        rail_text(x+8,288,key[id-4],down ? 15 : 0,down ? 0 : 14);
        rail_text(x+32,288,name[id-4],15,0);
        if (id==8) rail_text(x+80,288,seating[RAIL_MODE],14,0);
        return;
    }
    x=id==3 ? 520 : 432;
    w=id==1 ? 160 : 72;
    y=id==1 ? 220 : 254;
    bg=id==1 ? 14 : (down ? 0 : 3);
    box(x+2,y,w-4,2,down ? 8 : 15);
    box(x,y+2,w,24,down ? 8 : (id==1 ? 14 : 11));
    box(x+2,y+26,w-4,2,down ? 15 : (mono ? 15 : 6));
    box(x+2,y+2,w-4,24,bg);
    if (id==1) {
        sprite(rail_buttons+action,440,y+6);
        rail_text(536,y+6,"Enter",0,bg);
    } else rail_text(x+20,y+6,secondary[id-2],15,bg);
}

static void rail_controls(int full,int action)
{
    static int lastkey,lastaction;
    int i;
    if (full) {
        for (i=1;i<=8;++i) rail_button(i,action);
    } else {
        if (lastkey!=pressed) {
            if (lastkey) rail_button(lastkey,action);
            if (pressed) rail_button(pressed,action);
        }
        if (lastaction!=action && lastkey!=1 && pressed!=1)
            sprite(rail_buttons+action,440,226);
    }
    lastkey=pressed;
    lastaction=action;
}

int board_hit(int x,int y)
{
    if (y>=288) return x>=384 ? 8 : 4+x/96;
    if (x<432 || x>=592) return 0;
    if (y>=220 && y<248) return 1;
    if (y>=254 && y<282) return x<504 ? 2 : (x>=520 ? 3 : 0);
    return 0;
}
