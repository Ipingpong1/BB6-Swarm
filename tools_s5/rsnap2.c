/* rsnap.c: like snap.c but prints the tape as single-symbol runs "s^n" (compact for long runs).
   usage: rsnap <machine> <steps> <every_k_records> <side L|R|B> [maxruns]   (exploration only) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc,char**argv){ setvbuf(stdout,NULL,_IOLBF,0);
  const char*m=argv[1]; long long steps=atoll(argv[2]); long long every=atoll(argv[3]);
  char side=argc>4?argv[4][0]:'B'; long long maxruns=argc>5?atoll(argv[5]):100000;
  int W[6][2],D[6][2],N[6][2]; int ns=(strlen(m)+1)/7;
  for(int s=0;s<ns;s++)for(int r=0;r<2;r++){const char*p=m+s*7+r*3;
    if(p[2]=='-'||p[2]=='Z'){N[s][r]=-1;W[s][r]=0;D[s][r]=0;}else{W[s][r]=p[0]-'0';D[s][r]=p[1]=='R'?1:-1;N[s][r]=p[2]-'A';}}
  long long SZ=1<<27; unsigned char*tape=calloc(SZ,1); long long pos=SZ/2,lo=pos,hi=pos; int st=0; long long t=0,rec=0;
  while(t<steps){int r=tape[pos]; if(N[st][r]<0){printf("HALT %lld\n",t);return 0;}
    tape[pos]=W[st][r]; pos+=D[st][r]; st=N[st][r]; t++;
    if(pos<=0||pos>=SZ-1){fprintf(stderr,"tape overflow\n");return 1;}
    char sd=0; if(pos<lo){lo=pos;sd='L';} else if(pos>hi){hi=pos;sd='R';}
    if(sd&&(side=='B'||side==sd)){rec++; if(rec%every==0){
        long long nr=0; long long st0=lo; if(argc>6){ long long tail=atoll(argv[6]); long long c=0; st0=hi; while(st0>lo && c<tail){ if(tape[st0]!=tape[st0-1]) c++; st0--; } } else { for(long long i=lo+1;i<=hi;i++) if(tape[i]!=tape[i-1]) nr++; }
        if(nr+1>maxruns) continue;
        printf("%lld %lld %c ",t,hi-lo+1,sd);
        long long i=st0; while(i<=hi){ long long j=i; while(j+1<=hi&&tape[j+1]==tape[i]) j++;
          if(pos>=i&&pos<=j) printf("[%c@%lld]",'A'+st,pos-i);
          if(j==i) printf("%d ",tape[i]); else printf("%d^%lld ",tape[i],j-i+1); i=j+1; }
        putchar('\n');}}
  }
  printf("RUN %lld\n",t); return 0;}
