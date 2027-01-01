/* Lexical (§155) desktop. Each row uses an even y so its eight text
 * scanlines survive on a 200-line desktop. Coordinates exclude chrome. */
#define LX_LETTER 18
#define LX_PLAYER 44
#define LX_BAG 46
#define LX_BLANK 47
#define LX_MARK 48
#define LX_ARROW 49
#define LX_PLAY 50

static int ui_prev_press,ui_turn,ui_port;
static int slot_drawn[7];
static char ui_old[7][23],ui_str[23];
static int ui_x[12]={0,400,498,400,400,498,0,64,120,184,248,320};
static int ui_y[12]={0,212,262,262,240,240,288,288,288,288,288,288};
static int ui_w[12]={0,192,94,94,94,94,64,56,64,64,72,80};
static char *ui_text[12]={"","Play Word","Pass","Swap","Shuffle","Recall",
                           "F1 Help","F2 New","F5 Host","F6 Join","F9 Local",""};
static char *ui_ports[3]={"F10 Auto","F10 COM1","F10 COM2"};

static int ui_height(int i)
{
    if (i==1) return 26;
    return i<6?20:16;
}

int ui_hit(int x,int y)
{
    int i;
    if (y<212) return 0;
    for (i=1;i<=11;++i) {
        if (x>=ui_x[i] && x<ui_x[i]+ui_w[i] &&
            y>=ui_y[i] && y<ui_y[i]+ui_height(i)) return i;
    }
    return 0;
}

int ui_slot(int x,int y)
{
    if (x<408 || x>=576 || y<188 || y>=206) return -1;
    return (x-408)/24;
}

static int ui_dy(void) { return shift?0:4; }

static void ui_button(int i)
{
    int x,y,w,h,down,bg,fg;
    char *s;
    x=ui_x[i]; y=ui_y[i]; w=ui_w[i]; h=ui_height(i);
    down=pressed==i;
    s=i==11?ui_ports[link_port]:ui_text[i];
    if (i>=6) {
        bg=down?14:0;
        fg=down?0:14;
        box(x,y,w,h,bg);
        label(x,y+ui_dy(),s,fg,bg);
        return;
    }
    bg=down?(i==1?0:14):(i==1?14:3);
    fg=bg==14?0:15;
    box(x,y,w,h,down?8:6);
    box(x+2,y,w-4,h-2,down?8:14);
    box(x+2,y+2,w-4,h-4,bg);
    if (i==1 && !down) {
        sprite(LX_PLAY,408,216);
        label(544,216+ui_dy(),"Enter",0,14);
    } else label(x+w/2-os88_strlen(s)*4,y+2+ui_dy(),s,fg,bg);
}

/* One pair of labels and two columns of multiplier stamps. */
static void ui_side(void)
{
    int i;
    box(392,0,208,286,14);
    box(394,2,204,282,0);
    sprite(LX_PLAYER,408,2);
    sprite(LX_PLAYER+1,408,24);
    label(448,4+ui_dy(),"Player 1",15,0);
    label(448,26+ui_dy(),"Player 2",15,0);
    box(408,22,180,2,6);
    box(396,46,200,2,14);
    box(402,54,188,2,14);
    label(440,48+ui_dy()," RECENT PLAYS ",14,0);
    box(396,112,200,2,14);
    sprite(LX_BAG,408,114);
    for (i=0;i<4;++i) {
        sprite(i+1,400+(i/2)*104,134+(i%2)*18);
        label(432+(i/2)*104,134+(i%2)*18+ui_dy(),i<2?"Letter":"Word",15,0);
    }
    box(402,178,188,2,14);
    label(448,170+ui_dy()," YOUR RACK ",14,0);
    box(404,206,176,4,6);
    box(408,206,168,2,14);
}

static void ui_cell(int p)
{
    int x,y,id;
    x=(p%PITCH)*24;
    y=(p/PITCH)*18-2;
    if (chart[p]) id=LX_LETTER+chart[p]-'A';
    else {
        id=water[p];
        if (cur==p && (!net_mode || net_mode==captain+1)) id+=step==1?6:12;
    }
    sprite(id,x,y);
    if (berth[p]) sprite(LX_MARK,x,y+16);
}

static void ui_board(void)
{
    int i,p;
    box(0,0,392,16,0);
    box(0,16,24,270,0);
    box(384,16,8,270,0);
    box(0,0,2,286,14);
    box(386,0,2,286,14);
    if (!shift) box(0,0,388,2,14);
    for (i=0;i<15;++i) {
        ui_str[0]='A'+i;
        ui_str[1]=0;
        label(32+i*24,ui_dy(),ui_str,15,0);
        os88_utoa(i+1,ui_str);
        label(i<9?10:4,16+i*18+ui_dy(),ui_str,15,0);
    }
    for (i=1;i<=SIDE;++i)
        for (p=i*PITCH+1;p<=i*PITCH+SIDE;++p) ui_cell(p);
}

static void ui_help(void)
{
    static char *guide[]={
        "LEXICAL     /     HOW TO PLAY",
        "First word crosses the middle star.",
        "Build across or down. Link new words",
        "to old ones. Players judge spelling.",
        "Click a square and type, or choose",
        "a rack tile and click its square.",
        "Arrows move. Tab turns. Enter plays.",
        "Backspace takes one tile back.",
        "Esc recalls all. F7 shuffles.",
        "2L / 3L multiply the new letter.",
        "2W / 3W multiply the whole word.",
        "Bonuses count on the first use only.",
        "F3 swaps a rack. F4 passes.",
        "Two passes end the match.",
        "Null modem: F5 hosts, F6 joins.",
        "F10 picks a port before connecting.",
        "F9 local     F1 back to game"
    };
    int i;
    box(0,0,392,286,0);
    box(4,2,382,282,14);
    box(6,4,378,278,0);
    for (i=0;i<17;++i)
        label(32,6+16*i+ui_dy(),guide[i],i==0 || i==16?14:15,0);
}

static void ui_run(int n,int x,int y,char *s,int fg)
{
    int skip;
    skip=parlor_diff(ui_old[n],s);
    if (skip>=0 && span[0]) label(x+8*skip,y+ui_dy(),span,fg,0);
}

static char *ui_message(void)
{
    int points;
    if (instructions) return "F1 returns to play";
    if (done) return score[0]==score[1]?"Draw!":
                      (score[0]>score[1]?"Player 1 wins!":"Player 2 wins!");
    if (net_mode && !lx_canplay()) return net_ready?"Waiting for opponent":"Waiting for link";
    if (message) return message;
    if (armed>=0) return "Choose a square";
    if (count) {
        points=evaluate();
        if (points) {
            os88_strcpy(ui_str,step==1?"Across   +":"Down     +",23);
            os88_utoa(points,ui_str+10);
            return ui_str;
        }
        return "Keep building";
    }
    if (!cur) return "Pick a square";
    return step==1?"Across   Tab to turn":"Down     Tab to turn";
}

static void ui_scores(int full)
{
    int i;
    if (full || ui_turn!=captain) {
        ui_turn=captain;
        box(400,4+(1-captain)*22,8,16,0);
        sprite(LX_ARROW,400,4+captain*22);
    }
    for (i=0;i<2;++i) {
        int j;
        os88_utoa(score[i],ui_str+8);
        j=5-os88_strlen(ui_str+8);
        os88_strcpy(ui_str,"     ",6);
        os88_strcpy(ui_str+j,ui_str+8,6);
        ui_run(i,544,4+22*i,ui_str,15);
    }
    for (i=0;i<2;++i) ui_run(i+2,408,64+i*16,recent[i],15);
    /* A refused open leaves us local with the refusal in net_note. */
    ui_run(4,408,96,net_note && (net_mode || net_note[5]==':')?net_note:recent[2],15);
    os88_utoa(left,ui_str);
    os88_strcpy(ui_str+os88_strlen(ui_str)," tiles left",16);
    ui_run(5,448,116,ui_str,15);
    ui_run(6,408,288,ui_message(),15);
}

void game_draw(int full)
{
    int i,p,c,id,side;
    if (full) {
        if (instructions) ui_help();
        else ui_board();
        ui_side();
        box(0,286,600,2,14);
        box(400,288,200,16,0);
    }
    if (!instructions) {
        while (changed_count) {
            p=changes[--changed_count];
            queued[p]=0;
            if (!full) ui_cell(p);
        }
    }
    side=net_mode?net_mode-1:captain;
    for (i=0;i<RACK;++i) {
        c=net_mode && !net_ready?0:rack[side*RACK+i];
        id=c?LX_LETTER+c-'A':LX_BLANK;
        if (armed==i && side==captain) id+=64;
        if (full || slot_drawn[i]!=id) {
            slot_drawn[i]=id;
            sprite(id&63,408+i*24,188);
            if (id>=64) sprite(LX_MARK,408+i*24,204);
        }
    }
    if (full) {
        for (i=1;i<=11;++i) ui_button(i);
    } else {
        if (ui_prev_press!=pressed) {
            if (ui_prev_press) ui_button(ui_prev_press);
            if (pressed) ui_button(pressed);
        }
        if (link_port!=ui_port) ui_button(11);
    }
    ui_prev_press=pressed;
    ui_port=link_port;
    ui_scores(full);
}
