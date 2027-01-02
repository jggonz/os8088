/* HANGMAN.SAV (§155.5). A solo word is stored by index only.
 * The setter and solution editor never reach the disk transfer. */
#ifdef PARLOR_HOST
#include <stdint.h>
typedef uintptr_t HmOffset;
#else
typedef unsigned HmOffset;
#endif
static unsigned char hm_space[1023];
int hm_transfer(int save,unsigned char *sector);

static unsigned hm_sum(unsigned char *b)
{
    int i;
    unsigned n;
    n=1;
    for (i=0;i<510;++i) n=(n*31u+b[i])&65535u;
    return n;
}

static void hm_pack(unsigned char *b)
{
    int i;
    unsigned sum;
    b[0]='H'; b[1]='M'; b[2]=1; b[3]=round_no;
    b[4]=score/10; b[5]=word_id; b[6]=phase; b[7]=selection;
    b[8]=hint_used; b[9]=misses; b[10]=left_in_bag; b[11]=0;
    for (i=0;i<26;++i) b[12+i]=keys[i];
    for (i=0;i<LIVES;++i) b[38+i]=i<misses ? errors[i] : 0;
    for (i=0;i<left_in_bag;++i) b[44+i]=bag[i];
    for (i=44+left_in_bag;i<510;++i) b[i]=0;
    sum=hm_sum(b);
    b[510]=sum;
    b[511]=sum>>8;
}

static int hm_load(unsigned char *b)
{
    static unsigned char seen[BANK];
    int i,k,prior,hits,hidden;
    unsigned sum;
    char *word;
    if (b[0]!='H' || b[1]!='M' || b[2]!=1 || !b[3] || b[3]>ROUNDS) return 0;
    if (b[5]>=BANK || (b[6]!=PICK && b[6]!=WON && b[6]!=LOST)) return 0;
    if (b[7]>=26 || b[8]>1 || b[9]>LIVES || b[11]) return 0;
    if (b[10]<ROUNDS-b[3] || b[10]>BANK-b[3]) return 0;
    sum=hm_sum(b);
    if (b[510]!=(sum&255) || b[511]!=(sum>>8)) return 0;
    for (i=44+b[10];i<510;++i) if (b[i]) return 0;

    /* Subtract this round's award, then check for a possible number
     * of earlier wins. Each contributed 7..12 tens, each loss zero. */
    prior=b[4];
    if (b[6]==WON) prior-=12-b[9];
    for (i=0;i<b[3];++i) if (prior>=7*i && prior<=12*i) break;
    if (i==b[3]) return 0;

    for (i=0;i<(int)BANK;++i) seen[i]=0;
    seen[b[5]]=1;
    for (i=0;i<b[10];++i) {
        k=b[44+i];
        if (k>=(int)BANK || seen[k]) return 0;
        seen[k]=1;
    }

    /* For each letter, distinguish possible hits, recorded misses
     * and unused keys. A failed solution is a '?' with no key. */
    for (i=0;i<26;++i) seen[i]=0;
    word=words[b[5]];
    hidden=0;
    for (i=0;word[i];++i) {
        k=word[i]-'A';
        seen[k]=1;
        if (!b[12+k]) ++hidden;
    }
    for (i=0;i<b[9];++i) {
        k=b[38+i];
        if (k=='?') continue;
        k-='A';
        if (k<0 || k>=26 || seen[k]) return 0;
        seen[k]=2;
    }
    for (;i<LIVES;++i) if (b[38+i]) return 0;
    hits=0;
    for (i=0;i<26;++i) {
        k=b[12+i];
        if (k ? k!=seen[i] : seen[i]==2) return 0;
        if (k==1) ++hits;
    }
    if ((b[8] && !hits) || ((b[6]==WON)!=(hidden==0)) ||
        ((b[6]==LOST)!=(b[9]==LIVES))) return 0;

    round_no=b[3]; score=b[4]*10; word_id=b[5];
    phase=b[6]; selection=b[7]; hint_used=b[8]; misses=b[9];
    left_in_bag=b[10];
    for (i=0;i<26;++i) keys[i]=b[12+i];
    for (i=0;i<LIVES;++i) errors[i]=b[38+i];
    for (i=0;i<left_in_bag;++i) bag[i]=b[44+i];
    answer=word;
    topic=topics[word_id/PER_TOPIC];
    length=os88_strlen(word);
    remaining=hidden;
    guesses=hits+misses;
    duel_mode=solving=entry_len=0;
    for (i=0;i<=LIMIT;++i) secret[i]=entry[i]=0;
    note=0;
    return 1;
}

static char *hm_file(int save)
{
    unsigned char *b;
    if (duel_mode || phase==SETTING) return "Solo only";
    if (solving) return "Finish entry first";
    b=hm_space+((0-(HmOffset)hm_space)&511);
    if (save) {
        hm_pack(b);
        return hm_transfer(1,b) ? "Save failed" : "Match saved";
    }
    if (hm_transfer(0,b) || !hm_load(b)) return "No valid save";
    return "Match loaded";
}
