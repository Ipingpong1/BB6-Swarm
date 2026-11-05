/* snap.c: direct simulation from blank tape; prints raw tape at record events (new cell visited).
   usage: snap <machine> <steps> <every_k_records> [side L|R|B]
   output lines: t width side state headoffset tape(0/1 string)   (exploration only) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc,char**argv){ setvbuf(stdout,NULL,_IOLBF,0);
  const char*m=argv[1]; long long steps=atoll(argv[2]); long long every=atoll(argv[3]);
  char side=argc>4?argv[4][0]:'B';
  int W[6][2],D[6][2],N[6][2]; int ns=(strlen(m)+1)/7;
  for(int s=0;s<ns;s++)for(int r=0;r<2;r++){const char*p=m+s*7+r*3;
    if(p[2]=='-'||p[2]=='Z'){N[s][r]=-1;W[s][r]=0;D[s][r]=0;}else{W[s][r]=p[0]-'0';D[s][r]=p[1]=='R'?1:-1;N[s][r]=p[2]-'A';}}
  long long SZ=1<<24; unsigned char*tape=calloc(SZ,1); long long pos=SZ/2,lo=pos,hi=pos; int st=0; long long t=0,rec=0;
  while(t<steps){int r=tape[pos]; if(N[st][r]<0){printf("HALT %lld\n",t);return 0;}
    tape[pos]=W[st][r]; pos+=D[st][r]; st=N[st][r]; t++;
    if(pos<=0||pos>=SZ-1){fprintf(stderr,"tape overflow\n");return 1;}
    char sd=0; if(pos<lo){lo=pos;sd='L';} else if(pos>hi){hi=pos;sd='R';}
    if(sd&&(side=='B'||side==sd)){rec++; if(rec%every==0){printf("%lld %lld %c %c %lld ",t,hi-lo+1,sd,'A'+st,pos-lo);
        for(long long i=lo;i<=hi;i++)putchar('0'+tape[i]); putchar('\n');}}
  }
  printf("RUN %lld\n",t); return 0;}
