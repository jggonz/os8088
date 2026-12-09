import sys
sys.path.insert(0,'.')
import lzsa, os88lz
def lz4_stats(z):
    p,end=os88lz._tail_bounds(z); t=0; L=0; M=0; nm=0; nz=0
    while p<end:
        tok=z[p];p+=1;t+=1;ll=tok>>4
        if ll==15:
            while True:
                e=z[p];p+=1;ll+=e
                if e!=255:break
        p+=ll;L+=ll
        if ll: nz+=1
        if p>=end:break
        p+=2;ml=tok&15
        if ml==15:
            while True:
                e=z[p];p+=1;ml+=e
                if e!=255:break
        M+=ml+4;nm+=1
    return dict(tok=t,lit=L,mat=M,litruns=nz,tail=int.from_bytes(z[:2],'little'))
def s1_stats(z):
    p,end=os88lz._tail_bounds(z); t=0;L=0;M=0;o8=0;z0=0
    while p<end:
        tok=z[p];p+=1;t+=1;k=(tok>>4)&7
        if k==0: z0+=1
        if k==7: k,p=lzsa._rext(z,p,7,249,250)
        p+=k;L+=k
        p+=1
        if tok&0x80:p+=1
        else:o8+=1
        m=(tok&15)+3
        if m==18: m,p=lzsa._rext(z,p,18,239,238)
        M+=m
    return dict(tok=t,lit=L,mat=M,o8=o8,nolit=z0,litruns=t-z0,tail=int.from_bytes(z[:2],'little'))
if __name__=="__main__":
  d=open(sys.argv[1],'rb').read()
  f=os88lz.bcj_encode(d)
  z4=os88lz.compress(f,0,tight=True); z1=lzsa.lzsa1_compress(f)
  print('lz4',len(z4),lz4_stats(z4)); print('s1',len(z1),s1_stats(z1))


def lzb_stats(z):
    r = os88lz._BitIn(z)
    r.p, end = os88lz._tail_bounds(z)
    t = L = M = 0
    while r.p < end:
        if r.bit() == 0:
            r.byte(); L += 1
        else:
            ml = r.gamma(); r.gamma(); r.byte(); M += ml; t += 1
    return dict(tok=t, lit=L, mat=M, tail=int.from_bytes(z[:2], 'little'))


def s2_stats(z):
    # walk with the reference decoder's structure, counting
    p, end = os88lz._tail_bounds(z)
    st = {"p": p, "nib": None, "nibs": 0}
    def nib():
        st["nibs"] += 1
        if st["nib"] is None:
            b = z[st["p"]]; st["p"] += 1; st["nib"] = b & 15; return b >> 4
        v = st["nib"]; st["nib"] = None; return v
    def byte():
        b = z[st["p"]]; st["p"] += 1; return b
    t = L = M = reps = 0
    lr = [0]
    while st["p"] < end:
        tok = byte(); t += 1
        k = (tok >> 3) & 3
        if k == 3:
            v = nib()
            if v != 15: k = 3 + v
            else:
                b = byte()
                if b == 239: k = byte() | byte() << 8
                else: k = 18 + b
        st["p"] += k; L += k
        if k: lr[0] += 1
        x = tok >> 5
        if x < 2: nib()
        elif x < 4: byte()
        elif x < 6: nib(); byte()
        elif x == 6: byte(); byte()
        else: reps += 1
        m = (tok & 7) + 2
        if m == 9:
            v = nib()
            if v != 15: m = 9 + v
            else:
                b = byte()
                if b == 233: m = byte() | byte() << 8
                else: m = 24 + b
        M += m
    return dict(tok=t, lit=L, mat=M, nibs=st["nibs"], reps=reps, litruns=lr[0],
                tail=int.from_bytes(z[:2], 'little'))


def stats_of(fmt, z, n):
    """fmt name, stream (maybe filtered) -> dict incl. filt"""
    filt = os88lz.is_filtered(z, n)
    zz = z[2:] if filt else z
    f = {"lz4": lz4_stats, "lzb": lzb_stats, "s1": s1_stats, "s2": s2_stats,
         "lzt": None}[fmt]
    d = f(zz) if f else {}
    d["filt"] = filt
    d["z"] = len(z)
    return d
