/* bbsim.c — fast exact Turing machine simulator for the BB(6) swarm referee (s8).
 *
 * Machine format: bbchallenge standard text, e.g.
 *   1RB1RF_1LC1LB_1RD1LD_1RE0RA_---0LB_0LF0RC
 * States separated by '_'; each state has two 3-char transitions (read 0, read 1):
 * <write><dir><next>, with '---' = undefined (halts when reached), and next 'Z' or 'H'
 * also treated as halt. 2..6 states accepted (A..F).
 *
 * Step counting: every executed transition counts, INCLUDING the halting one
 * (so BB(5) champion = 47176870 whether written 1RZ or ---).
 *
 * Modes:
 *   bbsim sim <machine> [cap]          -> "HALT <steps>" / "UNKNOWN <cap>" (+ tape extent)
 *   bbsim batch <file> [cap]           -> one line per machine: <machine> HALT <n> | UNKNOWN
 *   bbsim firstuse <machine> [cap]     -> first step each transition is used (-1 = never)
 *   bbsim random <seed> <n> <cap> <min>-> random 6-state machines halting in [min,cap]
 *   bbsim mutate <file> <seed> <n> <cap> <min> -> single/double mutations of file machines
 *   bbsim cutoff <file> <cap> <min>    -> for each machine & each transition first used at
 *                                         step s in [min,cap], print machine with that
 *                                         transition undefined (halts at exactly s)
 * The tape is a flat byte array sized to the step cap (head can move at most cap cells).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#define MAXS 6
typedef struct { int8_t w, d, n; } Tr;   /* n: 0..5 state, -1 halt(---), */
typedef struct { Tr t[MAXS][2]; int ns; int defined[MAXS][2]; } TM;

static int parse(const char *s, TM *m){
    memset(m,0,sizeof *m);
    int ns=0; const char *p=s;
    while(*p && *p!=' ' && *p!='\n' && *p!='\t' && *p!='\r'){
        if(ns>=MAXS) return -1;
        for(int sym=0;sym<2;sym++){
            if(strlen(p)<3) return -1;
            if(p[0]=='-'&&p[1]=='-'&&p[2]=='-'){ m->t[ns][sym].w=0; m->t[ns][sym].d=1; m->t[ns][sym].n=-1; m->defined[ns][sym]=0; }
            else {
                if(p[0]!='0'&&p[0]!='1') return -1;
                if(p[1]!='L'&&p[1]!='R') return -1;
                m->t[ns][sym].w = p[0]-'0';
                m->t[ns][sym].d = (p[1]=='R')?1:-1;
                if(p[2]=='Z'||p[2]=='H'){ m->t[ns][sym].n=-1; }
                else if(p[2]>='A'&&p[2]<'A'+MAXS) m->t[ns][sym].n=p[2]-'A';
                else return -1;
                m->defined[ns][sym]=1;
            }
            p+=3;
        }
        ns++;
        if(*p=='_') p++;
        else break;
    }
    if(ns<1) return -1;
    for(int i=0;i<ns;i++) for(int j=0;j<2;j++) if(m->t[i][j].n>=ns) return -1;
    m->ns=ns;
    return 0;
}
static void fmt(const TM *m, char *out){
    char *o=out;
    for(int i=0;i<m->ns;i++){
        if(i) *o++='_';
        for(int j=0;j<2;j++){
            const Tr *t=&m->t[i][j];
            if(!m->defined[i][j]){ *o++='-';*o++='-';*o++='-'; }
            else { *o++='0'+t->w; *o++=(t->d>0)?'R':'L'; *o++=(t->n<0)?'Z':('A'+t->n); }
        }
    }
    *o=0;
}

/* Simulate up to cap steps. Returns steps if halted (>=1), 0 if not halted within cap.
 * tape must have >= 2*cap+3 bytes and be zeroed; head starts at cap+1. */
static uint64_t run(const TM *m, uint8_t *tape, uint64_t cap, int64_t *lo, int64_t *hi){
    /* flatten table for speed */
    int8_t W[MAXS*2], D[MAXS*2], N[MAXS*2];
    for(int i=0;i<m->ns;i++) for(int j=0;j<2;j++){ W[i*2+j]=m->t[i][j].w; D[i*2+j]=m->t[i][j].d; N[i*2+j]=m->t[i][j].n; }
    uint8_t *h = tape + cap + 1; uint8_t *mn=h,*mx=h;
    int st=0; uint64_t steps=0;
    while(steps<cap){
        int idx = st*2 + *h;
        steps++;
        int nx = N[idx];
        if(nx<0){ /* halting transition: write if defined-with-Z, else leave */
            if(m->defined[st][*h]){ *h=W[idx]; h+=D[idx]; }
            if(h<mn)mn=h; if(h>mx)mx=h;
            *lo = (int64_t)(mn-(tape+cap+1)); *hi=(int64_t)(mx-(tape+cap+1));
            return steps;
        }
        *h = W[idx]; h += D[idx]; st = nx;
        if(h<mn)mn=h; else if(h>mx)mx=h;
    }
    *lo = (int64_t)(mn-(tape+cap+1)); *hi=(int64_t)(mx-(tape+cap+1));
    return 0;
}
/* like run, but records first-use step of each transition */
static uint64_t run_firstuse(const TM *m, uint8_t *tape, uint64_t cap, int64_t first[MAXS][2]){
    for(int i=0;i<MAXS;i++) for(int j=0;j<2;j++) first[i][j]=-1;
    uint8_t *h = tape + cap + 1; int st=0; uint64_t steps=0;
    while(steps<cap){
        int sym=*h; steps++;
        if(first[st][sym]<0) first[st][sym]=(int64_t)steps;
        const Tr *t=&m->t[st][sym];
        if(t->n<0){ return steps; }
        *h=t->w; h+=t->d; st=t->n;
    }
    return 0;
}

static uint64_t rng_state=88172645463325252ULL;
static uint64_t rnd(void){ uint64_t x=rng_state; x^=x<<13; x^=x>>7; x^=x<<17; return rng_state=x; }

static void random_machine(TM *m, int ns){
    memset(m,0,sizeof *m); m->ns=ns;
    /* exactly one undefined transition (like the holdouts), start transition 1RB */
    int undef = 1 + (int)(rnd()%(ns*2-1));
    for(int i=0;i<ns;i++) for(int j=0;j<2;j++){
        int k=i*2+j;
        if(k==undef){ m->defined[i][j]=0; m->t[i][j].w=0; m->t[i][j].d=1; m->t[i][j].n=-1; continue; }
        m->defined[i][j]=1;
        if(k==0){ m->t[i][j].w=1; m->t[i][j].d=1; m->t[i][j].n=(ns>1)?1:0; continue; }
        m->t[i][j].w=rnd()&1; m->t[i][j].d=(rnd()&1)?1:-1; m->t[i][j].n=rnd()%ns;
    }
}
static void mutate_one(TM *m){
    int ns=m->ns; int i=rnd()%ns, j=rnd()&1;
    int what=rnd()%4;
    if(what==0 && (i||j)){ /* make undefined (new halt) — keep A0 defined */
        m->defined[i][j]=0; m->t[i][j].n=-1; m->t[i][j].w=0; m->t[i][j].d=1; return;
    }
    m->defined[i][j]=1;
    if(what==1) m->t[i][j].w^=1;
    else if(what==2) m->t[i][j].d=-m->t[i][j].d;
    else m->t[i][j].n=rnd()%ns;
}

static int read_lines(const char *fn, char ***out){
    FILE *f=fopen(fn,"r"); if(!f){perror(fn); exit(1);}
    char buf[1024]; int n=0, cap=1024; char **a=malloc(cap*sizeof *a);
    while(fgets(buf,sizeof buf,f)){
        char *s=buf; while(*s==' ')s++;
        /* allow "<id> <machine>" or "<machine> ..." : pick first token that parses */
        char *tok=strtok(s," \t\r\n"); char *pick=NULL; TM t;
        while(tok){ if(parse(tok,&t)==0 && strlen(tok)>=12){ pick=tok; break; } tok=strtok(NULL," \t\r\n"); }
        if(!pick) continue;
        if(n==cap){cap*=2;a=realloc(a,cap*sizeof *a);}
        a[n++]=strdup(pick);
    }
    fclose(f); *out=a; return n;
}

int main(int argc, char **argv){
    if(argc<3){ fprintf(stderr,"usage: see header\n"); return 2; }
    const char *mode=argv[1];
    if(!strcmp(mode,"sim")){
        TM m; if(parse(argv[2],&m)){fprintf(stderr,"bad machine\n");return 2;}
        uint64_t cap = argc>3? strtoull(argv[3],0,10) : 100000000ULL;
        uint8_t *tape=calloc(2*cap+3,1); int64_t lo,hi;
        clock_t c0=clock();
        uint64_t s=run(&m,tape,cap,&lo,&hi);
        double dt=(double)(clock()-c0)/CLOCKS_PER_SEC;
        if(s) printf("HALT %llu lo=%lld hi=%lld time=%.3fs\n",(unsigned long long)s,(long long)lo,(long long)hi,dt);
        else printf("UNKNOWN %llu lo=%lld hi=%lld time=%.3fs\n",(unsigned long long)cap,(long long)lo,(long long)hi,dt);
        return 0;
    }
    if(!strcmp(mode,"batch")){
        char **L; int n=read_lines(argv[2],&L);
        uint64_t cap = argc>3? strtoull(argv[3],0,10) : 1000000ULL;
        uint8_t *tape=malloc(2*cap+3); int64_t lo,hi;
        for(int i=0;i<n;i++){
            TM m; if(parse(L[i],&m)){ printf("%s PARSEFAIL\n",L[i]); continue; }
            memset(tape,0,2*cap+3);
            uint64_t s=run(&m,tape,cap,&lo,&hi);
            if(s){
                /* trace-minimal form: transitions never used before halting -> '---' */
                int64_t first[MAXS][2]; memset(tape,0,2*cap+3); run_firstuse(&m,tape,cap,first);
                TM mm=m; for(int a=0;a<m.ns;a++) for(int b=0;b<2;b++) if(first[a][b]<0){ mm.defined[a][b]=0; mm.t[a][b].n=-1; }
                char out[128]; fmt(&mm,out);
                printf("%s HALT %llu lo=%lld hi=%lld minimal=%s\n",L[i],(unsigned long long)s,(long long)lo,(long long)hi,out);
            }
            else printf("%s UNKNOWN %llu\n",L[i],(unsigned long long)cap);
            fflush(stdout);
        }
        return 0;
    }
    if(!strcmp(mode,"firstuse")){
        TM m; if(parse(argv[2],&m)){fprintf(stderr,"bad machine\n");return 2;}
        uint64_t cap = argc>3? strtoull(argv[3],0,10) : 10000000ULL;
        uint8_t *tape=calloc(2*cap+3,1); int64_t first[MAXS][2];
        uint64_t s=run_firstuse(&m,tape,cap,first);
        printf("%s %s %llu\n",argv[2], s?"HALT":"UNKNOWN", (unsigned long long)(s?s:cap));
        for(int i=0;i<m.ns;i++) for(int j=0;j<2;j++) printf("  %c%d first=%lld\n",'A'+i,j,(long long)first[i][j]);
        return 0;
    }
    if(!strcmp(mode,"cutoff")){
        /* for every machine and every transition first used at step s in [min,cap]:
           emit the machine with that transition replaced by '---' => halts at exactly s */
        char **L; int n=read_lines(argv[2],&L);
        uint64_t cap = argc>3? strtoull(argv[3],0,10) : 10000000ULL;
        uint64_t mn = argc>4? strtoull(argv[4],0,10) : 10000ULL;
        uint8_t *tape=malloc(2*cap+3); int64_t first[MAXS][2];
        for(int i=0;i<n;i++){
            TM m; if(parse(L[i],&m)) continue;
            memset(tape,0,2*cap+3);
            uint64_t s=run_firstuse(&m,tape,cap,first);
            for(int a=0;a<m.ns;a++) for(int b=0;b<2;b++){
                if(!m.defined[a][b]) continue;
                if(first[a][b]>=(int64_t)mn && (uint64_t)first[a][b]<=cap && (s==0 || (uint64_t)first[a][b]<=s)){
                    TM mm=m; mm.defined[a][b]=0; mm.t[a][b].n=-1; mm.t[a][b].w=0; mm.t[a][b].d=1;
                    char out[128]; fmt(&mm,out);
                    printf("%s %lld cutoff:%s@%c%d\n",out,(long long)first[a][b],L[i],'A'+a,b);
                }
            }
            fflush(stdout);
        }
        return 0;
    }
    if(!strcmp(mode,"random")){
        rng_state ^= strtoull(argv[2],0,10)*0x9E3779B97F4A7C15ULL; for(int i=0;i<10;i++) rnd();
        uint64_t n=strtoull(argv[3],0,10), cap=strtoull(argv[4],0,10), mn=strtoull(argv[5],0,10);
        uint8_t *tape=malloc(2*cap+3); int64_t lo,hi;
        for(uint64_t k=0;k<n;k++){
            TM m; random_machine(&m,6);
            memset(tape,0,2*cap+3);
            uint64_t s=run(&m,tape,cap,&lo,&hi);
            if(s>=mn){ char out[128]; fmt(&m,out); printf("%s %llu random\n",out,(unsigned long long)s); fflush(stdout);}
            else if(s==0 && argc>6 && !strcmp(argv[6],"survivors")){ char out[128]; fmt(&m,out); fprintf(stderr,"%s UNKNOWN %llu random\n",out,(unsigned long long)cap); }
        }
        return 0;
    }
    if(!strcmp(mode,"mutate")){
        char **L; int n=read_lines(argv[2],&L);
        rng_state ^= strtoull(argv[3],0,10)*0x9E3779B97F4A7C15ULL; for(int i=0;i<10;i++) rnd();
        uint64_t N=strtoull(argv[4],0,10), cap=strtoull(argv[5],0,10), mn=strtoull(argv[6],0,10);
        uint8_t *tape=malloc(2*cap+3); int64_t lo,hi;
        for(uint64_t k=0;k<N;k++){
            TM m; const char *src=L[rnd()%n]; if(parse(src,&m)) continue;
            int nm = 1 + (rnd()%2);
            for(int q=0;q<nm;q++) mutate_one(&m);
            memset(tape,0,2*cap+3);
            uint64_t s=run(&m,tape,cap,&lo,&hi);
            if(s>=mn){ char out[128]; fmt(&m,out); printf("%s %llu mutate:%s\n",out,(unsigned long long)s,src); fflush(stdout);}
            else if(s==0 && argc>7 && !strcmp(argv[7],"survivors")){ char out[128]; fmt(&m,out); fprintf(stderr,"%s UNKNOWN %llu mutate:%s\n",out,(unsigned long long)cap,src); }
        }
        return 0;
    }
    if(!strcmp(mode,"evolve")){
        /* evolve <seedfile> <seed> <iters> <cap> <min>: pool-based hill climb.
           pool = behaviourally-distinct halters (key: trace-minimal form). */
        char **L; int n=read_lines(argv[2],&L);
        rng_state ^= strtoull(argv[3],0,10)*0x9E3779B97F4A7C15ULL; for(int i=0;i<10;i++) rnd();
        uint64_t iters=strtoull(argv[4],0,10), cap=strtoull(argv[5],0,10), mn=strtoull(argv[6],0,10);
        uint8_t *tape=malloc(2*cap+3); int64_t lo,hi; int64_t first[MAXS][2];
        size_t HS=1<<20; char **hset=calloc(HS,sizeof(char*));
        int pcap=1<<16, pn=0; TM *pool=malloc(pcap*sizeof(TM)); uint64_t *psteps=malloc(pcap*sizeof(uint64_t));
        #define HINS(key) ({ uint64_t h=1469598103934665603ULL; for(const char*q=(key);*q;q++){h^=(unsigned char)*q;h*=1099511628211ULL;} size_t i=h&(HS-1); int found=0; while(hset[i]){ if(!strcmp(hset[i],(key))){found=1;break;} i=(i+1)&(HS-1);} if(!found) hset[i]=strdup(key); !found; })
        for(int i=0;i<n;i++){ TM m; if(parse(L[i],&m)) continue; if(m.ns!=6){ /* pad */ for(int s=m.ns;s<6;s++) for(int j=0;j<2;j++){m.defined[s][j]=0;m.t[s][j].n=-1;} m.ns=6; }
            memset(tape,0,2*cap+3); uint64_t s=run_firstuse(&m,tape,cap,first); if(!s) continue;
            TM mm=m; for(int a=0;a<6;a++) for(int b=0;b<2;b++) if(first[a][b]<0){mm.defined[a][b]=0;mm.t[a][b].n=-1;}
            for(int a=0;a<6;a++) for(int b=0;b<2;b++) if(mm.t[a][b].n<0){mm.defined[a][b]=0;}
            char key[128]; fmt(&mm,key); if(HINS(key) && pn<pcap){ pool[pn]=m; psteps[pn]=s; pn++; } }
        fprintf(stderr,"evolve: pool starts with %d distinct halters\n",pn);
        for(uint64_t k=0;k<iters && pn>0;k++){
            /* pick parent: half the time uniformly, half the time among the longest-running quarter */
            int pi; if(rnd()&1) pi=rnd()%pn; else { pi=rnd()%pn; for(int t=0;t<3;t++){ int pj=rnd()%pn; if(psteps[pj]>psteps[pi]) pi=pj; } }
            TM m=pool[pi]; int nm=1+(rnd()%3); for(int q=0;q<nm;q++) mutate_one(&m);
            memset(tape,0,2*cap+3); uint64_t s=run_firstuse(&m,tape,cap,first);
            if(s<mn) continue;
            TM mm=m; for(int a=0;a<6;a++) for(int b=0;b<2;b++) if(first[a][b]<0 || mm.t[a][b].n<0){mm.defined[a][b]=0;mm.t[a][b].n=-1;}
            char key[128]; fmt(&mm,key);
            if(HINS(key)){ if(pn<pcap){ pool[pn]=m; psteps[pn]=s; pn++; } char out[128]; fmt(&m,out); printf("%s %llu evolve\n",out,(unsigned long long)s); fflush(stdout); }
        }
        fprintf(stderr,"evolve: pool ends with %d\n",pn);
        return 0;
    }
    fprintf(stderr,"unknown mode\n"); return 2;
}
