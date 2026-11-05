// s3-counters: direct simulator with snapshot events.
// usage: tmsim <machine> <maxsteps> <mode> [arg]
//  mode 0: run, print final status only
//  mode 1: snapshot whenever the head visits a new extreme cell (left or right), after first `arg` steps
//  mode 2: snapshot whenever transition arg (e.g. "C0") fires
//  mode 3: snapshot every arg steps
// snapshot line: step <tab> head_pos_rel_to_leftmost <tab> state <tab> tape(bits from leftmost to rightmost visited)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define TAPE (1<<26)
static unsigned char tape[TAPE];
int main(int argc,char**argv){
  if(argc<4){fprintf(stderr,"usage\n");return 1;}
  const char*m=argv[1]; long long maxs=atoll(argv[2]); int mode=atoi(argv[3]);
  long long arg = argc>4? atoll(argv[4]):0; int tst=-1,tsym=-1;
  if(mode==2){tst=argv[4][0]-'A'; tsym=argv[4][1]-'0';}
  long long maxsnap = argc>5? atoll(argv[5]): 2000000;
  int wr[6][2],mv[6][2],nx[6][2];
  for(int s=0;s<6;s++)for(int b=0;b<2;b++){const char*t=m+s*7+b*3;
    if(t[0]=='-'){wr[s][b]=-1;mv[s][b]=0;nx[s][b]=-1;}
    else{wr[s][b]=t[0]-'0';mv[s][b]=(t[1]=='R')?1:-1;nx[s][b]=t[2]-'A';}}
  long long pos=TAPE/2,lo=pos,hi=pos; int st=0; long long step=0, snaps=0;
  while(step<maxs){
    int b=tape[pos];
    if(nx[st][b]<0){printf("HALT\t%lld\t%c%d\n",step,'A'+st,b);return 0;}
    int fire = (mode==2 && st==tst && b==tsym);
    tape[pos]=wr[st][b]; pos+=mv[st][b]; st=nx[st][b]; step++;
    if(pos<0||pos>=TAPE){printf("OVERFLOW\t%lld\n",step);return 0;}
    int ev=0;
    if(pos<lo){lo=pos; if(mode==1&&step>=arg)ev=1;}
    if(pos>hi){hi=pos; if(mode==1&&step>=arg)ev=1;}
    if(fire)ev=1;
    if(mode==3 && step%arg==0)ev=1;
    if(ev){ printf("%lld\t%lld\t%c\t",step,pos-lo,'A'+st);
      for(long long i=lo;i<=hi;i++)putchar('0'+tape[i]); putchar('\n');
      if(++snaps>=maxsnap)return 0;}
  }
  printf("RUN\t%lld\twidth=%lld\n",step,hi-lo+1);
  return 0;
}
