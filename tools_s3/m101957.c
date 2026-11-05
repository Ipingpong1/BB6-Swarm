// macro map of 101957 from config 0^inf <D 1^N 0^inf (head on rightmost 1, state D)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TS (1<<22)
static unsigned char t[TS];
int main(int argc,char**argv){
  const char*m="1RB1LA_1LC0RE_1LF1LD_0RB0LA_1RC1RE_---0LD";
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*x=m+s*7+b*3; if(x[0]=='-'){nx[s][b]=-1;continue;} wr[s][b]=x[0]-'0';mv[s][b]=x[1]=='R'?1:-1;nx[s][b]=x[2]-'A';}
  int N0=atoi(argv[1]), N1=atoi(argv[2]); long long maxs=atoll(argv[3]);
  for(int N=N0;N<=N1;N++){
    memset(t,0,TS); long long base=TS/2; for(int i=0;i<N;i++)t[base+i]=1;
    long long h=base-1; int q=3; long long st=0; long long lo=base, hi=base+N-1; long long ones=N;
    int done=0;
    while(st<maxs){
      int b=t[h]; if(nx[q][b]<0){printf("%d HALT %lld\n",N,st);done=1;break;}
      if(t[h]!=wr[q][b]){ ones += wr[q][b]? 1:-1; }
      t[h]=wr[q][b]; h+=mv[q][b]; q=nx[q][b]; st++;
      if(h<lo)lo=h; if(h>hi)hi=h;
      if(q==3 && t[h]==0 && t[h+1]==1 && st>1){
        // check solid block ending at h with nothing else: ones count equals run length
        long long j=h+1; while(t[j]==1) j++; long long run=j-h-1;
        if(run==ones){printf("%d -> %lld  (%lld steps)\n",N,run,st);done=1;break;}
      }
    }
    if(!done)printf("%d ? (>%lld)\n",N,maxs);
  }
}
