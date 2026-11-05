// 17454: from X(N) = 0^inf 1^N 0 C> 0^inf run until A(M) = 0^inf 1^M A> 0^inf (or halt)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TS (1<<27)
static unsigned char t[TS];
int main(int argc,char**argv){
  const char*m="1RB---_0RC0RE_1RD1RF_1LE0LB_1RC0LD_1RC1RA";
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*x=m+s*7+b*3; if(x[0]=='-'){nx[s][b]=-1;continue;} wr[s][b]=x[0]-'0';mv[s][b]=x[1]=='R'?1:-1;nx[s][b]=x[2]-'A';}
  long long N=atoll(argv[1]); long long maxs=atoll(argv[2]); int levels=argc>3; long long hiw=0;
  long long base=TS/2; for(long long i=0;i<N;i++)t[base+i]=1;
  long long h=base+N+1; int q=2; long long st=0, ones=N;
  while(st<maxs){
    int b=t[h]; if(nx[q][b]<0){printf("%lld HALT after %lld steps\n",N,st);return 0;}
    if(t[h]!=wr[q][b]) ones+= wr[q][b]?1:-1;
    t[h]=wr[q][b]; h+=mv[q][b]; q=nx[q][b]; st++;
    if(h<1||h>=TS-1){printf("overflow\n");return 0;}
    if(levels && q==2 && t[h]==0 && t[h-1]==0 && t[h-2]==1 && h>hiw){
      // level boundary  P 1^n 0 C>  at the right end: print prefix (cells before the last 1-run) and n
      long long j=h-2; while(t[j]==1) j--; long long n=h-2-j;
      long long lo=base-5; while(lo<j && t[lo]==0) lo++;
      printf("  L %lld n=%lld P=",st,n); for(long long i=lo;i<=j;i++)putchar('0'+t[i]); putchar('\n');
    }
    if(h>hiw)hiw=h;
    if(q==0 && t[h]==0 && t[h-1]==1){
      long long j=h-1; while(t[j]==1) j--; if(h-1-j==ones){printf("%lld -> %lld after %lld steps\n",N,ones,st);return 0;}
    }
  }
  printf("%lld LIMIT %lld steps\n",N,st); return 0;
}
