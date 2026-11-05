// s3-counters: fast one-parameter family map.  usage:
//   cfammap <machine> "<key>" N0 N1 maxsteps
// key: tokens separated by spaces, e.g. "0^inf <E (10)^@ 1 0^inf" (exactly one '@' exponent; other tokens are
// literal bit strings, optionally with a numeric exponent like 1^3 or (10)^2).  Head token X> or <X.
// For each N: build the tape, run until (a) halt, or (b) an edge event (head on the outermost cell beyond the
// visited region on the head's side ... i.e. head reading a blank with all cells beyond it blank) where the
// state/orientation match the key and the tape equals the key instantiated with some M.  Prints N -> M steps.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TS (1<<26)
static unsigned char t[TS];
typedef struct { char w[16]; int wl; long long e; int var; } Tok;
static Tok L[64], R[64]; static int nl, nr; static int hq, hdir;  // hdir=1: X> (reads first cell of R); -1: <X
static int parse_tok(const char*s, Tok*o){
  char buf[64]; strncpy(buf,s,63); buf[63]=0; char*c=strchr(buf,'^');
  o->var=0; o->e=1;
  if(c){*c=0; if(c[1]=='@'){o->var=1;o->e=0;} else o->e=atoll(c+1);}
  char*w=buf; if(w[0]=='('){w++; w[strlen(w)-1]=0;}
  strcpy(o->w,w); o->wl=strlen(w); return 1;
}
static void parse_key(const char*key){
  char k[1024]; strncpy(k,key,1023); char*save; nl=nr=0; int side=0;
  for(char*tok=strtok_r(k," ",&save);tok;tok=strtok_r(NULL," ",&save)){
    if(!strcmp(tok,"0^inf")) continue;
    int l=strlen(tok);
    if(l==2 && tok[1]=='>'){hq=tok[0]-'A';hdir=1;side=1;continue;}
    if(l==2 && tok[0]=='<'){hq=tok[1]-'A';hdir=-1;side=1;continue;}
    Tok*o= side? &R[nr++] : &L[nl++]; parse_tok(tok,o);
  }
}
// write the key with exponent N starting at base; returns head position; *lo,*hi = written region
static long long build(long long N, long long base, long long*lo, long long*hi){
  long long p=base;
  for(int i=0;i<nl;i++){ long long e=L[i].var?N:L[i].e; for(long long j=0;j<e;j++) for(int k=0;k<L[i].wl;k++) t[p++]=L[i].w[k]-'0'; }
  long long head;
  if(hdir==1){ head=p; } else { head=p-1; }
  for(int i=0;i<nr;i++){ long long e=R[i].var?N:R[i].e; for(long long j=0;j<e;j++) for(int k=0;k<R[i].wl;k++) t[p++]=R[i].w[k]-'0'; }
  *lo=base; *hi=p-1;
  if(hdir==-1 && nl==0) head=base-1;   // <X with empty left part reads the blank left of base
  return head;
}

static void geom(long long M, long long*len, long long*ph, long long*f1, long long*l1){
  long long p=0; *f1=-1; *l1=-1;
  for(int side=0; side<2; side++){
    if(side==1){ *ph = (hdir==1)? p : p-1; if(hdir==-1 && nl==0) *ph=-1; }
    Tok*T = side? R : L; int n = side? nr : nl;
    for(int i=0;i<n;i++){
      long long e=T[i].var?M:T[i].e; if(e==0) continue;
      int fi=-1, la=-1; for(int k=0;k<T[i].wl;k++) if(T[i].w[k]=='1'){ if(fi<0) fi=k; la=k; }
      if(fi>=0){ if(*f1<0) *f1=p+fi; *l1=p+(e-1)*T[i].wl+la; }
      p += e*T[i].wl;
    }
  }
  *len=p;
}
static long long patlen(long long N){ long long s=0; for(int i=0;i<nl;i++) s+=(L[i].var?N:L[i].e)*L[i].wl; for(int i=0;i<nr;i++) s+=(R[i].var?N:R[i].e)*R[i].wl; return s; }
int main(int argc,char**argv){
  const char*m=argv[1]; parse_key(argv[2]); long long N0=atoll(argv[3]),N1=atoll(argv[4]),maxs=atoll(argv[5]);
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*x=m+s*7+b*3; if(x[0]=='-'){nx[s][b]=-1;continue;} wr[s][b]=x[0]-'0';mv[s][b]=x[1]=='R'?1:-1;nx[s][b]=x[2]-'A';}
  // per-unit length of the variable part
  long long varw=0; for(int i=0;i<nl;i++) if(L[i].var) varw+=L[i].wl; for(int i=0;i<nr;i++) if(R[i].var) varw+=R[i].wl;
  long long fones=0, vones=0;
  for(int i=0;i<nl;i++){ int o=0; for(int k=0;k<L[i].wl;k++) o+=L[i].w[k]-'0'; if(L[i].var) vones+=o; else fones+=o*L[i].e; }
  for(int i=0;i<nr;i++){ int o=0; for(int k=0;k<R[i].wl;k++) o+=R[i].w[k]-'0'; if(R[i].var) vones+=o; else fones+=o*R[i].e; }
  for(long long N=N0;N<=N1;N++){
    long long base=TS/2, lo, hi; memset(t+base-(TS/4), 0, TS/2);
    long long h=build(N,base,&lo,&hi); int q=hq; long long st=0; int done=0;
    long long ones=fones+vones*N;
    long long vlo=lo, vhi=hi; if(h<vlo)vlo=h; if(h>vhi)vhi=h;
    while(st<maxs){
      int b=t[h]; if(nx[q][b]<0){printf("%lld HALT %lld\n",N,st);done=1;break;}
      if(t[h]!=wr[q][b]) ones += wr[q][b]? 1 : -1;
      t[h]=wr[q][b]; h+=mv[q][b]; q=nx[q][b]; st++;
      if(h<=1||h>=TS-2){printf("%lld OVERFLOW\n",N);done=1;break;}
      int edge=0;
      if(h<vlo){vlo=h; edge=(hdir==-1);} if(h>vhi){vhi=h; edge=(hdir==1);}
      if(edge && q==hq){
        // find nonblank extent
        long long a=vlo, z=vhi; while(a<=z && t[a]==0) a++; while(z>=a && t[z]==0) z--;
        // candidate M from total length: the pattern's literal (outer) zeros are stripped by the comparison below
        long long fixedlen=patlen(0);
        long long span = (hdir==1)? (h - (a<h?a:h)) : (z - h);
        long long Mc = varw? (span - fixedlen)/varw : 0; if(Mc<0) Mc=0;
        long long Mlo = Mc - (fixedlen/ (varw?varw:1)) - 4; if(Mlo<0) Mlo=0;
        if(vones>0){ if((ones-fones)<0 || (ones-fones)%vones) continue; Mlo = Mc = (ones-fones)/vones; }
        for(long long M=Mlo; M<=Mc+4 && (vones==0 || M==Mlo); M++){
          long long plen = fixedlen + varw*M;
          { long long gl, gph, gf, gl1; geom(M, &gl, &gph, &gf, &gl1); long long goff = h - gph;
            if(gf>=0){ if(a!=gf+goff || z!=gl1+goff) continue; } else if(a<=z) continue; }
          // build pattern in scratch at a far region and compare aligned at head
          static unsigned char pt[1<<22]; long long sb=(1<<21); long long plo,phi; memset(pt+sb-4, 0, plen+8);
          // reuse build into t? use local copy: emulate build into pt
          long long p=sb, ph;
          for(int i=0;i<nl;i++){ long long e=L[i].var?M:L[i].e; for(long long j=0;j<e;j++) for(int k=0;k<L[i].wl;k++) pt[p++]=L[i].w[k]-'0'; }
          ph = (hdir==1)? p : p-1; if(hdir==-1 && nl==0) ph=sb-1;
          for(int i=0;i<nr;i++){ long long e=R[i].var?M:R[i].e; for(long long j=0;j<e;j++) for(int k=0;k<R[i].wl;k++) pt[p++]=R[i].w[k]-'0'; }
          plo=sb; phi=p-1;
          // compare: every cell of the tape region [a,z] and pattern region must agree relative to head
          int ok=1; long long off=h-ph;
          { long long p1=plo; while(p1<=phi && pt[p1]==0) p1++; long long p2=phi; while(p2>=p1 && pt[p2]==0) p2--;
            if(p1<=phi){ if(a!=p1+off || z!=p2+off) continue; } else { if(a<=z) continue; } }
          long long c0 = (a < plo+off)? a : plo+off, c1 = (z > phi+off)? z : phi+off;
          for(long long c=c0;c<=c1 && ok;c++){ int tv=(c>=0&&c<TS)?t[c]:0; long long pc=c-off; int pv=(pc>=plo&&pc<=phi)?pt[pc]:0; if(tv!=pv) ok=0; }
          if(ok){ printf("%lld -> %lld %lld\n",N,M,st); done=1; break; }
        }
        if(done) break;
      }
    }
    if(!done) printf("%lld LIMIT %lld\n",N,maxs);
    fflush(stdout);
  }
}
