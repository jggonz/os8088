/* Lexical §153.1. 2400 baud, 8N1 via os88cable.inc.
 * Body 01 'L' 'X', role | (action << 2), sender nonce, peer nonce,
 * next turn number (all little-endian words), 15 bytes of action.
 * Action zero is greeting, heartbeat or cumulative acknowledgement.
 * Every accepted play advances the turn number on both ends exactly
 * once. A reported next turn implicitly acknowledges the previous one. */
int net_mode, net_ready;
char *net_note="Local game";
unsigned char lx_rx[25];       /* written by lk_take */
static unsigned char lx_turn[25], lx_hello[25];
static unsigned lx_me, lx_peer, lx_seq, lx_last, lx_sent;
static int lx_pending, lx_quiet, lx_port;

int lx_start(int port);
int lx_step(void);
void lx_stop(void);
void lx_lock(void);
void lx_write(unsigned char *body);

static void lx_put(unsigned char *p,unsigned v)
{
    p[0]=v;
    p[1]=v>>8;
}

static unsigned lx_get(unsigned char *p)
{
    return p[0] | ((unsigned)p[1]<<8);
}

static void lx_send(int action)
{
    unsigned char *p;
    p=action ? lx_turn : lx_hello;
    p[0]=1;
    p[1]='L';
    p[2]='X';
    p[3]=net_mode | (action<<2);
    lx_put(p+4,lx_me);
    lx_put(p+6,lx_peer);
    lx_put(p+8,lx_seq);
    lx_write(p);
    lx_sent=os88_ticks();
}

void lx_close(void)
{
    if (net_mode) {
        later(0);
        lx_stop();
    }
    net_mode=net_ready=lx_pending=lx_quiet=lx_port=0;
    net_note="Local game";
}

static void lx_fail(char *s)
{
    lx_close();
    net_note=s;
}

void lx_open(int mode,int port)
{
    lx_close();
    if (!mode) {
        game_new();
        return;
    }
    net_mode=mode;
    if (!later(2)) {
        lx_fail("Local: no timer");
        return;
    }
    if (lx_start(port)<0) {
        lx_fail("Local: port refused");
        return;
    }
    lx_peer=lx_seq=0;
    lx_me=(unsigned)rnd(32767) ^ os88_ticks() ^ (lx_me+1);
    if (!lx_me) lx_me=1;
    net_note=mode==1 ? "Host seeking P2" : "Join seeking P1";
}

int lx_canplay(void)
{
    return !net_mode || (net_ready && !lx_quiet && !lx_pending &&
                         captain+1==net_mode);
}

void lx_emit(int kind,unsigned char *data)
{
    int i;
    if (!net_mode) return;
    for (i=0;i<15;++i) lx_turn[10+i]=data[i];
    lx_send(kind);
    ++lx_seq;
    lx_pending=1;
    net_note="Sending turn...";
}

static void lx_status(void)
{
    if (net_mode==1) net_note=lx_port==1 ? "Host P1 on COM1" : "Host P1 on COM2";
    else net_note=lx_port==1 ? "Join P2 on COM1" : "Join P2 on COM2";
}

static int lx_receive(void)
{
    unsigned id,target,n;
    int k,change;
    k=lx_rx[3]>>2;
    if ((lx_rx[3]&3)!=3-net_mode || k>3) return 0;
    id=lx_get(lx_rx+4);
    target=lx_get(lx_rx+6);
    n=lx_get(lx_rx+8);
    if (!id || (target && target!=lx_me)) return 0;
    if (net_ready && (id!=lx_peer || !target)) return 0;
    if (!net_ready && (n || (!target && k))) return 0;
    lx_lock();
    lx_last=os88_ticks();
    change=0;
    if (!net_ready) {
        lx_peer=id;
        if (!target) {                 /* require an echo of our nonce */
            lx_send(0);
            return 0;
        }
        net_ready=1;
        lx_deal(net_mode==1 ? lx_me : lx_peer);
        lx_status();
        lx_send(0);
        change=2;
    }
    if (lx_quiet) {
        lx_quiet=0;
        lx_status();
        change=1;
    }
    if (n==lx_seq && lx_pending) {
        lx_pending=0;
        lx_status();
        change=1;
    }
    if (!k) return change;
    if (n==lx_seq && captain+1!=net_mode && !done) {
        if (!lx_apply(k,lx_rx+10)) {
            net_note="Invalid remote turn";
            return change ? change : 1;
        }
        ++lx_seq;
        lx_status();
        if (!change) change=1;
    }
    /* A duplicate can mean the last ACK was lost. Repeat only the
     * acknowledgement, even when the previous play ended the game. */
    lx_send(0);
    return change;
}

int lx_poll(void)
{
    int port,change;
    unsigned now;
    if (!net_mode) return 0;
    port=lx_step();
    if (port==-1) {
        lx_fail("Local: no serial port");
        return 1;
    }
    change=0;
    if (port<0 && port!=lx_port) {
        lx_port=port;
        net_note=port==-2 ? "Port busy, retrying" : "Move mouse or pick COM";
        change=1;
    }
    if (port>0) {
        if (port!=lx_port) {
            if (lx_port<0) {
                net_note=net_mode==1 ? "Host seeking P2" : "Join seeking P1";
                change=1;
            }
            lx_port=port;
            lx_send(0);
        }
        if (lx_rx[0]) change=lx_receive();
        now=os88_ticks();
        if (net_ready && !lx_quiet && (unsigned)(now-lx_last)>=144) {
            lx_quiet=1;
            net_note="Check cable or Local";
            change=1;
        }
        if ((unsigned)(now-lx_sent)>=(net_ready && !lx_pending ? 36 : 12)) {
            if (lx_pending) {
                lx_write(lx_turn);
                lx_sent=now;
            } else lx_send(0);
        }
    }
    if (!later(2)) {
        lx_fail("Local: no timer");
        return 1;
    }
    return change;
}
