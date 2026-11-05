/* macrosim.c — s8 referee: independent accelerated TM simulator (block macro machine + chain steps).
 * Exact step counting in 128-bit integers. Used to cross-check HALT claims beyond direct simulation
 * and to verify catalogue halters in the 1e9..1e13 range. Design follows Marxen–Buntrock macro
 * machines (no code reused). Usage:
 *   macrosim <machine> <k> [max_macro_steps] [max_base_steps_as_double]
 * Output: HALT <steps>  |  NONHALT-INBLOCK <steps>  |  NONHALT-SWEEP <steps>  |  UNKNOWN <steps>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
typedef unsigned __int128 u128;
#define MAXS 6
static int8_t W[MAXS][2], D[MAXS][2], N[MAXS][2]; static int ns;
static int parse(const char *s){
    ns=0; const char*p=s;
    while(*p){ if(ns>=MAXS) return -1;
        for(int b=0;b<2;b++){ if(!p[0]||!p[1]||!p[2]) return -1;
            if(p[0]=='-'){ N[ns][b]=-1; W[ns][b]=0; D[ns][b]=1; }
            else { W[ns][b]=p[0]-'0'; D[ns][b]=(p[1]=='R')?1:-1; N[ns][b]=(p[2]=='Z'||p[2]=='H'||p[2]=='-')?-1:(p[2]-'A'); }
            p+=3; }
        ns++; if(*p=='_') p++; else break; }
    for(int i=0;i<ns;i++) for(int b=0;b<2;b++) if(N[i][b]>=ns) return -1;
    return 0;
}
/* macro transition table: index (q, d, block) */
typedef struct { int8_t type; /* 0=unset 1=move 2=halt 3=loop */ int8_t q2, d2; uint32_t nb; uint64_t steps; } MT;
static MT *mt; static int K; static uint32_t A;
static MT macro(int q, int d, uint32_t blk){
    size_t idx=((size_t)(q*2+(d>0))<<K)|blk; if(mt[idx].type) return mt[idx];
    uint8_t cells[32]; for(int i=0;i<K;i++) cells[i]=(blk>>(K-1-i))&1;
    int pos=(d>0)?0:K-1; uint64_t st=0; MT r; memset(&r,0,sizeof r);
    uint64_t limit=(uint64_t)ns*K*(1ULL<<K)+2;
    while(1){
        if(pos<0||pos>=K){ r.type=1; r.q2=q; r.d2=(pos<0)?-1:1; break; }
        int b=cells[pos]; if(N[q][b]<0){ st++; r.type=2; break; }
        cells[pos]=W[q][b]; pos+=D[q][b]; q=N[q][b]; st++;
        if(st>limit){ r.type=3; break; }
    }
    uint32_t nb=0; for(int i=0;i<K;i++) nb=(nb<<1)|cells[i];
    r.nb=nb; r.steps=st; mt[idx]=r; return r;
}
typedef struct { uint32_t b; uint64_t c; } Run;   /* c==0 means infinite (only for the bottom zero run) */
typedef struct { Run *a; size_t n, cap; } Stack;
static void push(Stack *s, uint32_t b, uint64_t c){
    if(s->n && s->a[s->n-1].b==b){ if(s->a[s->n-1].c==0||c==0) s->a[s->n-1].c=0; else s->a[s->n-1].c+=c; return; }
    if(s->n==s->cap){ s->cap=s->cap?2*s->cap:1024; s->a=realloc(s->a,s->cap*sizeof(Run)); }
    s->a[s->n].b=b; s->a[s->n].c=c; s->n++;
}
static void print128(u128 v){ char buf[64]; int i=63; buf[i]=0; if(!v){ printf("0"); return; } while(v){ buf[--i]='0'+(int)(v%10); v/=10; } printf("%s",buf+i); }
int main(int argc,char**argv){
    if(argc<3){ fprintf(stderr,"usage: macrosim <machine> <k> [max_macro_steps] [max_base_steps]\n"); return 2; }
    if(parse(argv[1])){ fprintf(stderr,"bad machine\n"); return 2; }
    K=atoi(argv[2]); if(K<1||K>20){ fprintf(stderr,"bad k\n"); return 2; } A=1u<<K;
    uint64_t maxm = argc>3? strtoull(argv[3],0,10) : 200000000ULL;
    double maxbase = argc>4? atof(argv[4]) : 1e300;
    mt=calloc((size_t)ns*2<<K, sizeof(MT));
    Stack L={0},R={0}; push(&L,0,0); push(&R,0,0);   /* infinite zero runs at the bottom */
    int q=0,d=1; u128 steps=0; uint64_t m;
    for(m=0;m<maxm;m++){
        Stack *F=(d>0)?&R:&L, *B=(d>0)?&L:&R;
        Run *top=&F->a[F->n-1];
        MT t=macro(q,d,top->b);
        if(t.type==2){ steps+=t.steps; printf("HALT "); print128(steps); printf(" macro_steps=%llu\n",(unsigned long long)m+1); return 0; }
        if(t.type==3){ printf("NONHALT-INBLOCK "); print128(steps); printf("\n"); return 0; }
        if(t.q2==q && t.d2==d){ /* chain over the whole run */
            if(top->c==0){ printf("NONHALT-SWEEP "); print128(steps); printf("\n"); return 0; }
            uint64_t c=top->c; F->n--; push(B,t.nb,c); steps+=(u128)c*t.steps;
        } else {
            if(top->c==0){ /* peel one copy off the infinite zero run: it stays infinite */ }
            else if(top->c==1) F->n--; else top->c--;
            if(t.d2==d) push(B,t.nb,1); else push(F,t.nb,1);
            q=t.q2; d=t.d2; steps+=t.steps;
        }
        if((double)steps>maxbase) break;
    }
    printf("UNKNOWN "); print128(steps); printf(" macro_steps=%llu runs=%zu+%zu\n",(unsigned long long)m,L.n,R.n);
    return 0;
}
