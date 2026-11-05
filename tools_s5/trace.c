/* trace.c: print raw tape every k steps in window [t0,t1]: trace <machine> <t0> <t1> <k> */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc,char**argv){
  const char*m=argv[1]; long long t0=atoll(argv[2]),t1=atoll(argv[3]),k=atoll(argv[4]);
  int W[6][2],D[6][2],N[6][2]; int ns=(strlen(m)+1)/7;
  for(int s=0;s<ns;s++)for(int r=0;r<2;r++){const char*p=m+s*7+r*3;
    if(p[2]=='-'||p[2]=='Z'){N[s][r]=-1;W[s][r]=0;D[s][r]=0;}else{W[s][r]=p[0]-'0';D[s][r]=p[1]=='R'?1:-1;N[s][r]=p[2]-'A';}}
  long long SZ=1<<24; unsigned char*tape=calloc(SZ,1); long long pos=SZ/2,lo=pos,hi=pos; int st=0; long long t=0;
  while(t<=t1){
    if(t>=t0 && (t-t0)%k==0){printf("%lld %lld . %c %lld ",t,hi-lo+1,'A'+st,pos-lo);
        for(long long i=lo;i<=hi;i++)putchar('0'+tape[i]); putchar('\n');}
    int r=tape[pos]; if(N[st][r]<0){printf("HALT %lld\n",t);return 0;}
    tape[pos]=W[st][r]; pos+=D[st][r]; st=N[st][r]; t++;
    if(pos<lo)lo=pos; if(pos>hi)hi=pos;
  }
  return 0;}
