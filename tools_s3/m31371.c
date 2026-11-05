// 31371: from C(N) = 0^inf <A 1^N 0 1 0^inf run to the next C(M) or halt
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TS (1<<24)
static unsigned char t[TS];
int main(int argc,char**argv){
  const char*m="1RB1LA_0LC0RC_1LE1RD_1RE1RC_1LF0LA_---1LE";
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*x=m+s*7+b*3; if(x[0]=='-'){nx[s][b]=-1;continue;} wr[s][b]=x[0]-'0';mv[s][b]=x[1]=='R'?1:-1;nx[s][b]=x[2]-'A';}
  int N0=atoi(argv[1]),N1=atoi(argv[2]); long long maxs=atoll(argv[3]);
  for(int N=N0;N<=N1;N++){
    memset(t,0,TS); long long base=TS/2; for(int i=0;i<N;i++)t[base+i]=1; t[base+N+1]=1;
    long long h=base-1; int q=0; long long st=0, ones=N+1; int done=0;
    while(st<maxs){
      int b=t[h]; if(nx[q][b]<0){printf("%d HALT %lld\n",N,st);done=1;break;}
      if(t[h]!=wr[q][b]) ones+= wr[q][b]?1:-1;
      t[h]=wr[q][b]; h+=mv[q][b]; q=nx[q][b]; st++;
      if(q==0 && t[h]==0 && t[h+1]==1 && st>1){
        long long j=h+1; while(t[j]==1) j++; long long run=j-h-1;
        if(t[j]==0 && t[j+1]==1 && t[j+2]==0 && run+1==ones){printf("%d -> %lld %lld\n",N,run,st);done=1;break;}
      }
    }
    if(!done)printf("%d ? %lld\n",N,maxs);
  }
}
