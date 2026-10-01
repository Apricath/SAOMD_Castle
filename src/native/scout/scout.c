#include "scout.h"
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <limits.h>
#ifdef _WIN32
#include <io.h>
#include <windows.h>
#define sync_file _commit
#define file_no _fileno
#else
#include <unistd.h>
#define sync_file fsync
#define file_no fileno
#endif
static uint32_t checksum(const void*p,size_t n){const unsigned char*b=p;uint32_t h=2166136261u;while(n--)h=(h^*b++)*16777619u;return h;}
static int valid(const ScoutState*s){
 if(s->owned>>SCOUT_COUNT||s->count>SCOUT_MAX_DRAW||s->crystals>INT_MAX)return 0;
 if(s->request&&s->count!=1&&s->count!=11)return 0;
 for(unsigned i=0;i<s->count;i++)if(!s->results[i].id||s->results[i].rarity<2||s->results[i].rarity>4||s->results[i].owned>1)return 0;
 return 1;
}
int scout_load(const char*path,ScoutState*out){
 FILE*f=fopen(path,"rb");if(!f)return errno==ENOENT?0:-1;
 uint32_t h[4];ScoutState s={0};
 int ok=fread(h,1,sizeof(h),f)==sizeof(h)&&fread(&s,1,sizeof(s),f)==sizeof(s);
 if(ok)ok=fgetc(f)==EOF&&!ferror(f)&&h[0]==0x31544353&&h[1]==1&&h[2]==sizeof(s)&&h[3]==checksum(&s,sizeof(s))&&valid(&s);
 fclose(f);if(!ok)return -1;*out=s;return 1;
}
int scout_store(const char*path,const ScoutState*s){
 if(!valid(s))return -1;
 char tmp[512];if(snprintf(tmp,sizeof(tmp),"%s.tmp",path)>=(int)sizeof(tmp))return -1;
 uint32_t h[]={0x31544353,1,sizeof(*s),checksum(s,sizeof(*s))};FILE*f=fopen(tmp,"wb");if(!f)return -1;
 int bad=fwrite(h,1,sizeof(h),f)!=sizeof(h)||fwrite(s,1,sizeof(*s),f)!=sizeof(*s);
 if(fflush(f)||sync_file(file_no(f)))bad=1;
 if(fclose(f))bad=1;
#ifdef _WIN32
 if(!bad&&!MoveFileExA(tmp,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))bad=1;
#else
 if(!bad&&rename(tmp,path))bad=1;
#endif
 if(bad)remove(tmp);
 return bad?-1:0;
}
static int uniform(ScoutRandom rng,void*ctx,uint32_t n,uint32_t*out){
 uint32_t v,threshold=(uint32_t)(-n)%n;
 for(unsigned attempt=0;attempt<128;attempt++){if(rng(ctx,&v))return -1;if(v>=threshold){*out=v%n;return 0;}}
 return -1;
}
int scout_pick(const ScoutCard*cards,ScoutRandom rng,void*ctx,unsigned*out){
 uint32_t roll,index;unsigned tier,n=0;
 if(uniform(rng,ctx,100,&roll))return -1;
 tier=roll<SCOUT_RATE_4?4:roll<SCOUT_RATE_4+SCOUT_RATE_3?3:2;
 for(unsigned i=0;i<SCOUT_COUNT;i++)if(cards[i].rarity==tier)n++;
 if(!n||uniform(rng,ctx,n,&index))return -1;
 for(unsigned i=0;i<SCOUT_COUNT;i++)if(cards[i].rarity==tier&&index--==0){*out=i;return 0;}
 return -1;
}
int scout_draw(const char*path,ScoutState*s,const ScoutCard*cards,uint64_t request,uint32_t count,ScoutRandom rng,void*ctx){
 if(!request||(count!=1&&count!=11)||!valid(s))return -1;
 if(request==s->request)return count==s->count?1:-1;
 if(request!=s->request+1)return -1;
 ScoutState next=*s;next.request=request;next.count=count;memset(next.results,0,sizeof(next.results));
 for(unsigned i=0;i<count;i++){
  unsigned k;if(scout_pick(cards,rng,ctx,&k))return -1;
  ScoutResult*r=next.results+i;r->id=cards[k].id;r->rarity=cards[k].rarity;r->owned=(next.owned>>k)&1;
  r->replacement=r->owned?(r->rarity==4?SCOUT_REPLACE_4:r->rarity==3?SCOUT_REPLACE_3:SCOUT_REPLACE_2):0;
  if(next.crystals>INT_MAX-r->replacement)return -1;
  next.crystals+=r->replacement;next.owned|=UINT64_C(1)<<k;
 }
 if(scout_store(path,&next))return -1;
 *s=next;return 0;
}
