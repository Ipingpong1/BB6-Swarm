// 17454: from level config 0^inf 1^x (10)^y 1^n 0 C> 0^inf run to the next level boundary
// (P 1^n' 0 C> at a new rightmost cell, P = remaining prefix) or an exit A(M) = 1^M A>, or halt.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TS (1<<24)
static unsigned char t[TS];
int main(int argc,char**argv){
  const char*m="1RB---_0RC0RE_1RD1RF_1LE0LB_1RC0LD_1RC1RA";
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*x=m+s*7+b*3; if(x[0]=='-'){nx[s][b]=-1;continue;} wr[s][b]=x[0]-'0';mv[s][b]=x[1]=='R'?1:-1;nx[s][b]=x[2]-'A';}
  int X1=atoi(argv[1]),Y1=atoi(argv[2]),N0=atoi(argv[3]),N1=atoi(argv[4]); long long maxs=atoll(argv[5]);
  for(int x=0;x<=X1;x++) for(int y=0;y<=Y1;y++) for(int n=N0;n<=N1;n++){
    memset(t,0,TS); long long base=TS/2, p=base;
    for(int i=0;i<x;i++)t[p++]=1; for(int i=0;i<y;i++){t[p++]=1;t[p++]=0;} for(int i=0;i<n;i++)t[p++]=1; p++;
    long long h=p, hiw=p; int q=2; long long st=0; long long ones=x+y+n; int done=0;
    while(st<maxs){
      int b=t[h]; if(nx[q][b]<0){printf("x=%d y=%d n=%d (n%%3=%d): HALT after %lld\n",x,y,n,n%3,st);done=1;break;}
      if(t[h]!=wr[q][b]) ones+= wr[q][b]?1:-1;
      t[h]=wr[q][b]; h+=mv[q][b]; q=nx[q][b]; st++;
      if(q==2 && t[h]==0 && t[h-1]==0 && t[h-2]==1 && h>hiw && st>1){
        long long j=h-2; while(t[j]==1) j--; long long nn=h-2-j;
        long long lo=base-50; while(lo<j && t[lo]==0) lo++;
        printf("x=%d y=%d n=%d (n%%3=%d): level n'=%lld P=",x,y,n,n%3,nn); for(long long i=lo;i<=j;i++)putchar('0'+t[i]); printf(" c=%lld\n", 3*nn-8LL*n); done=1; break;
      }
      if(h>hiw)hiw=h;
      if(q==0 && t[h]==0 && t[h-1]==1){ long long j=h-1; while(t[j]==1) j--; if(h-1-j==ones){printf("x=%d y=%d n=%d (n%%3=%d): EXIT M=%lld\n",x,y,n,n%3,ones);done=1;break;} }
    }
    if(!done) printf("x=%d y=%d n=%d: LIMIT\n",x,y,n);
  }
}
