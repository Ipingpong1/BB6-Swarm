/* simple.c: at record events, if tape splits into <= K maximal blocks of period 1 or 2, print them as
   (w)^n tokens.  usage: simple <machine> <steps> <K> [side]   (exploration only) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned char*tape; 
int main(int argc,char**argv){ setvbuf(stdout,NULL,_IOLBF,0);
  const char*m=argv[1]; long long steps=atoll(argv[2]); int K=atoi(argv[3]); char side=argc>4?argv[4][0]:'B';
  int W[6][2],D[6][2],N[6][2]; int ns=(strlen(m)+1)/7;
  for(int s=0;s<ns;s++)for(int r=0;r<2;r++){const char*p=m+s*7+r*3;
    if(p[2]=='-'||p[2]=='Z'){N[s][r]=-1;W[s][r]=0;D[s][r]=0;}else{W[s][r]=p[0]-'0';D[s][r]=p[1]=='R'?1:-1;N[s][r]=p[2]-'A';}}
  long long SZ=1<<25; tape=calloc(SZ,1); long long pos=SZ/2,lo=pos,hi=pos; int st=0; long long t=0;
  long long bs[64],be[64];
  while(t<steps){int r=tape[pos]; if(N[st][r]<0){printf("HALT %lld\n",t);return 0;}
    tape[pos]=W[st][r]; pos+=D[st][r]; st=N[st][r]; t++;
    if(pos<=2||pos>=SZ-3){fprintf(stderr,"tape overflow\n");return 1;}
    char sd=0; if(pos<lo){lo=pos;sd='L';} else if(pos>hi){hi=pos;sd='R';}
    if(sd&&(side=='B'||side==sd)){
      /* greedy: block = maximal run with period 1 if possible, else period 2 */
      int nb=0; long long i=lo; int ok=1;
      while(i<=hi){ if(nb>=K){ok=0;break;}
        long long j=i; while(j+1<=hi&&tape[j+1]==tape[i]) j++;
        if(j==i && i+1<=hi){ long long k=i+1; while(k+1<=hi&&tape[k+1]==tape[k-1]) k++; if(k-i+1>=4) j=k; }
        bs[nb]=i; be[nb]=j; nb++; i=j+1; }
      if(ok){ printf("%lld %lld %c ",t,hi-lo+1,sd);
        for(int b=0;b<nb;b++){ long long L=be[b]-bs[b]+1; int hp=(pos>=bs[b]&&pos<=be[b]);
          if(L==1||(L<4&&tape[bs[b]]!=tape[bs[b]+1])){for(long long q=bs[b];q<=be[b];q++){ if(q==pos)printf("[%c>",'A'+st); putchar('0'+tape[q]); if(q==pos)putchar(']');} putchar(' ');}
          else if(tape[bs[b]]==tape[bs[b]+1]) printf("%s(%d)^%lld ",hp?"*":"",tape[bs[b]],L);
          else printf("%s(%d%d)^%lld %s ",hp?"*":"",tape[bs[b]],tape[bs[b]+1],L/2,L%2?(tape[bs[b]]?"1":"0"):"");
          if(hp&&L>1) printf("{%c@%lld} ",'A'+st,pos-bs[b]); }
        if(pos<lo||pos>hi) printf("[%c> outside]",'A'+st);
        putchar('\n'); }
    }
  }
  printf("RUN %lld\n",t); return 0;}
