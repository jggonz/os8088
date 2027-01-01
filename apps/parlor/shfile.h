/* STARHOP.SAV (§154.3). Hole numbers on disk are 1..121 in row order.
 * The game always builds its hole table before the first file command.
 * Keep every untrusted byte outside the live board until validation ends. */
#ifdef PARLOR_HOST
#include <stdint.h>
typedef uintptr_t ShOffset;
#else
typedef unsigned ShOffset;
#endif
static unsigned char sh_space[1023], sh_pos[BOARD];
int sh_transfer(int save, unsigned char *sector);

static unsigned sh_sum(unsigned char *p)
{
    int i;
    unsigned n;
    n=1;
    for (i=0;i<510;++i) n=(n*31u+p[i])&65535u;
    return n;
}

static void sh_pack(unsigned char *b)
{
    int i,j;
    unsigned sum;
    b[0]='S'; b[1]='H'; b[2]=1; b[3]=mode;
    b[4]=turn; b[5]=winner; b[6]=history; b[7]=0;
    sh_pos[0]=0;
    for (i=0;i<NHOLES;++i) {
        b[8+i]=board[hole[i]];
        sh_pos[hole[i]]=i+1;
    }
    for (i=0;i<history;++i) {
        j=(head_move+MEMORY-history+i)%MEMORY;
        b[129+2*i]=sh_pos[from[j]];
        b[130+2*i]=sh_pos[to[j]];
    }
    for (i=129+history*2;i<510;++i) b[i]=0;
    sum=sh_sum(b);
    b[510]=sum;
    b[511]=sum>>8;
}

/* Verify an undo endpoint by finding an ordinary step or a connected
 * chain of jumps. Both endpoints are empty in sh_pos during this check.
 * A visited landing (8) is still empty for purposes of jumping over it. */
static int sh_path(int a,int b)
{
    static int pending[NHOLES];
    int first,last,i,q,m,d,ok;
    pending[0]=a;
    sh_pos[a]=8;
    first=ok=0;
    last=1;
    while (first<last && !ok) {
        q=pending[first++];
        for (i=0;i<6;++i) {
            d=stride[i];
            m=q+d;
            if (q==a && m==b) { ok=1; break; }
            if (!sh_pos[m] || sh_pos[m]>6) continue;
            m+=d;
            if (m==b) { ok=1; break; }
            if (!sh_pos[m]) {
                sh_pos[m]=8;
                pending[last++]=m;
            }
        }
    }
    while (last) sh_pos[pending[--last]]=0;
    return ok;
}

/* Computers pass only if every marble is completely blocked. */
static int sh_blocked(int s)
{
    int i,q,j,d;
    for (i=0;i<NHOLES;++i) {
        q=hole[i];
        if (sh_pos[q]!=s) continue;
        for (j=0;j<6;++j) {
            d=stride[j];
            if (sh_pos[q+d]!=WALL && (!sh_pos[q+d] || !sh_pos[q+d+d])) return 0;
        }
    }
    return 1;
}

static int sh_valid(unsigned char *b)
{
    static int total[7],home[7];
    int m,t,w,n,i,j,s,a,z,cpu;
    unsigned sum;
    if (b[0]!='S' || b[1]!='H' || b[2]!=1 || b[7] || b[6]>MEMORY) return 0;
    m=b[3]; t=b[4]; w=b[5];
    if (m>=sizeof(seats)/sizeof(seats[0])) return 0;
    n=0;
    while (seats[m][n]) ++n;
    if (t>=n || (w && w!=seats[m][t])) return 0;
    /* A computer game drops the oldest complete round on overflow.
     * A win leaves the final mover on turn instead of advancing it. */
    cpu=m==0 || m==5;
    if (cpu && ((!w && t) || b[6]>MEMORY/n*n ||
                b[6]%n!=(t+(w!=0))%n)) return 0;
    sum=sh_sum(b);
    if (b[510]!=(sum&255) || b[511]!=(sum>>8)) return 0;
    for (i=129+2*b[6];i<510;++i) if (b[i]) return 0;
    for (i=0;i<7;++i) total[i]=home[i]=0;
    for (i=0;i<BOARD;++i) sh_pos[i]=WALL;
    for (i=0;i<NHOLES;++i) {
        s=b[8+i];
        if (s>6) return 0;
        sh_pos[hole[i]]=s;
        if (s) {
            ++total[s];
            if (camp[hole[i]]==opposite[s]) ++home[s];
        }
    }
    for (i=0;i<n;++i) total[seats[m][i]]-=10;
    for (i=1;i<=6;++i)
        if (total[i] || ((home[i]==10)!=(w==i))) return 0;

    /* Rewind newest to oldest on the scratch board, checking the team
     * on turn and the empty origin before every relocation. */
    for (i=b[6]-1;i>=0;--i) {
        if (!w || i!=b[6]-1) t=t ? t-1 : n-1;
        s=seats[m][t];
        a=b[129+2*i];
        z=b[130+2*i];
        if (!a && !z) {
            if (!cpu || !t || (w && i==b[6]-1) || !sh_blocked(s)) return 0;
            continue;
        }
        if (!a || !z || a>NHOLES || z>NHOLES) return 0;
        a=hole[a-1]; z=hole[z-1];
        if (sh_pos[z]!=s || sh_pos[a]) return 0;
        sh_pos[z]=0;
        if (!sh_path(a,z)) return 0;
        sh_pos[a]=s;
        j=opposite[s];
        home[s]+=(camp[a]==j)-(camp[z]==j);
        if (home[s]==10) return 0;
    }
    return 1;
}

static char *sh_file(int save)
{
    int i,a,z;
    unsigned char *b;
    if (waiting) return "Computer moving";
    if (hops) return "Finish jump first";
    b=sh_space+((0-(ShOffset)sh_space)&511);
    if (save) {
        sh_pack(b);
        return sh_transfer(1,b) ? "Save failed" : "Game saved";
    }
    if (sh_transfer(0,b) || !sh_valid(b)) return "No valid save";
    mode=b[3];
    game_new();
    turn=b[4]; winner=b[5]; history=b[6];
    player=seats[mode][turn];
    for (i=0;i<NHOLES;++i) board[hole[i]]=b[8+i];
    for (i=0;i<history;++i) {
        a=b[129+2*i]; z=b[130+2*i];
        from[i]=a ? hole[a-1] : 0;
        to[i]=z ? hole[z-1] : 0;
    }
    head_move=history%MEMORY;
    return "Game loaded";
}
