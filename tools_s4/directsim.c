// Read machines (one per line, first token) from stdin, direct-simulate up to MAXST steps,
// print "<machine> HALT <steps> <ones>" or "<machine> RUN".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define TAPE (1<<24)
static uint8_t tape[TAPE];
int main(int argc, char **argv){
  long maxst = atol(argv[1]); char line[256];
  while (fgets(line, sizeof line, stdin)){
    char m[128]; if (sscanf(line, "%127s", m) != 1) continue;
    int w[8][2], mv[8][2], nx[8][2]; int ns = (strlen(m)+1)/7;
    for (int s=0;s<ns;s++) for(int b=0;b<2;b++){ char *t=m+s*7+b*3; if(t[0]=='-'||t[2]=='Z'||t[2]=='-'){nx[s][b]=-1;w[s][b]=1;mv[s][b]=1;} else {w[s][b]=t[0]-'0'; mv[s][b]=t[1]=='R'?1:-1; nx[s][b]=t[2]-'A';} }
    long pos=TAPE/2, lo=pos, hi=pos; int q=0; long st=0; int halted=0;
    while (st<maxst){ int b=tape[pos]; if(nx[q][b]<0){st++; tape[pos]=1; halted=1; break;} tape[pos]=w[q][b]; pos+=mv[q][b]; q=nx[q][b]; st++; if(pos<lo)lo=pos; if(pos>hi)hi=pos; if(pos<=1||pos>=TAPE-2) break; }
    long ones=0; for(long i=lo;i<=hi;i++){ ones+=tape[i]; tape[i]=0; }
    if (halted) printf("%s HALT %ld %ld\n", m, st, ones); else printf("%s RUN\n", m);
    fflush(stdout);
  }
}
