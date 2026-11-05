// Generate random 6-state 2-symbol TMs (in canonical-ish form) and print those that halt
// after at least MINSTEPS and at most MAXSTEPS steps: "<machine> <steps> <ones>".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define TAPE (1<<22)
static uint8_t tape[TAPE];
static uint64_t rng_s;
static uint64_t rnd(void){ rng_s ^= rng_s<<13; rng_s ^= rng_s>>7; rng_s ^= rng_s<<17; return rng_s; }
int main(int argc, char **argv){
  long n = atol(argv[1]); long minst = atol(argv[2]); long maxst = atol(argv[3]); rng_s = strtoull(argv[4],0,10)*2654435761ULL+1;
  int found = 0;
  for (long it=0; it<n; it++){
    int w[6][2], mv[6][2], nx[6][2];
    for(int s=0;s<6;s++)for(int b=0;b<2;b++){ w[s][b]=rnd()&1; mv[s][b]=(rnd()&1)?1:-1; nx[s][b]=rnd()%6; }
    int hs = rnd()%6, hb = rnd()%2; if (hs==0 && hb==0) hb=1;
    nx[hs][hb] = -1;
    w[0][0]=1; mv[0][0]=1; nx[0][0]=1; // A0 = 1RB
    long pos = TAPE/2; int q=0; long st=0; int ok=0; long lo=pos, hi=pos;
    while (st < maxst){
      int b = tape[pos];
      if (nx[q][b] < 0){ st++; tape[pos]=1; ok=1; break; }
      tape[pos]=w[q][b]; pos+=mv[q][b]; q=nx[q][b]; st++; if(pos<lo)lo=pos; if(pos>hi)hi=pos;
      if (pos<=0||pos>=TAPE-1) break;
    }
    if (ok && st >= minst){
      long ones=0; for(long i=lo;i<=hi;i++) ones+=tape[i];
      char buf[64]; int k=0;
      for(int s=0;s<6;s++){ for(int b=0;b<2;b++){ if(nx[s][b]<0){buf[k++]='-';buf[k++]='-';buf[k++]='-';} else {buf[k++]='0'+w[s][b];buf[k++]=mv[s][b]>0?'R':'L';buf[k++]='A'+nx[s][b];} } if(s<5) buf[k++]='_'; }
      buf[k]=0; printf("%s %ld %ld\n", buf, st, ones); fflush(stdout); found++;
    }
    if (lo < 1) lo = 1; if (hi > TAPE-2) hi = TAPE-2; memset(tape+lo,0,hi-lo+1);
  }
  fprintf(stderr, "found %d\n", found);
}
