/* Checkers save slot, §154.2. Keep the current board and the latest
 * twelve complete undo positions in one sector. Never trust board indices
 * supplied by a file, including the inactive positions in the undo ring. */
static Byte ck_space[1023];
int ck_transfer(int save,Byte *sector);

static unsigned ck_sum(Byte *p)
{
    int i;
    unsigned n;
    n=1;
    for (i=0;i<510;++i) n=n*31+p[i];
    return n;
}

static int ck_square(int p)
{
    return p>=11 && p<=88 && p%10>0 && p%10<=8 && ((p%10+p/10)&1);
}

static int ck_valid(Byte *b)
{
    int i,j,n,a,c;
    unsigned sum;
    Byte *p;
    sum=ck_sum(b);
    if (b[0]!='C' || b[1]!='K' || b[2]!=1 || b[3]>1 || b[4]>DRAW ||
        b[6]>12 || b[7] || b[510]!=(sum&255) || b[511]!=(sum>>8)) return 0;
    if (b[5] && (!ck_square(b[5]) || b[5]!=b[10] || b[4])) return 0;
    p=b+8;
    for (i=0;i<=b[6];++i) {
        if ((p[0]!=RED && p[0]!=IVORY) || p[3]>80) return 0;
        if ((p[1] || p[2]) && (!ck_square(p[1]) || !ck_square(p[2]))) return 0;
        a=c=0;
        for (j=0;j<32;++j) {
            n=p[4+j];
            if (n>4) return 0;
            if (n) {
                if (n&1) ++a; else ++c;
            }
        }
        if (a>12 || c>12 || ((!a || !c) && (i || !b[4]))) return 0;
        p+=36;
    }
    return 1;
}

static void ck_pack(Byte *b)
{
    int i,j,n;
    unsigned sum;
    Byte *p;
    for (i=0;i<512;++i) b[i]=0;
    b[0]='C'; b[1]='K'; b[2]=1;
    b[3]=solo; b[4]=won; b[5]=chain; b[6]=saved>12 ? 12 : saved;
    p=b+8;
    p[0]=turn; p[1]=prev; p[2]=dest; p[3]=quiet;
    for (i=0;i<32;++i) p[4+i]=board[dark[i]];
    for (i=0;i<b[6];++i) {
        n=(head+KEEP-b[6]+i)&(KEEP-1);
        p+=36;
        p[0]=side[n]; p[1]=start[n]; p[2]=endpos[n]; p[3]=age[n];
        for (j=0;j<32;++j) p[4+j]=past[(n<<5)+j];
    }
    sum=ck_sum(b);
    b[510]=sum;
    b[511]=sum>>8;
}

void ck_file(int save)
{
    int i,j;
    Byte *b,*p;
    b=(Byte *)(((unsigned)ck_space+511)&0xfe00);
    if (save) {
        ck_pack(b);
        note=ck_transfer(1,b) ? "Save failed" : "Game saved";
        return;
    }
    if (ck_transfer(0,b) || !ck_valid(b)) {
        note="No valid save";
        return;
    }
    later(0);
    game_new();
    solo=b[3]; won=b[4]; chain=picked=b[5]; saved=head=b[6];
    p=b+8;
    turn=p[0]; prev=p[1]; dest=p[2]; quiet=p[3];
    for (i=0;i<32;++i) board[dark[i]]=p[4+i];
    for (i=0;i<saved;++i) {
        p+=36;
        side[i]=p[0]; start[i]=p[1]; endpos[i]=p[2]; age[i]=p[3];
        for (j=0;j<32;++j) past[(i<<5)+j]=p[4+j];
    }
    tally();
    generate();
    if (!nmoves && !won) won=3-turn;
    note="Game loaded";
    board_redraw=1;
    reply();
}
