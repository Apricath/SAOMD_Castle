#include "rogue.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <math.h>
#ifdef _WIN32
#include <io.h>
#include <windows.h>
#define fsync _commit
#define fileno _fileno
#else
#include <unistd.h>
#endif
static uint32_t hash(const void*p,size_t n){const unsigned char*b=p;uint32_t h=2166136261u;while(n--)h=(h^*b++)*16777619u;return h;}
static unsigned random_word(uint32_t*s){uint32_t x=*s;x^=x<<13;x^=x>>17;x^=x<<5;return *s=x;}
static unsigned pick(uint32_t*s,unsigned n){uint32_t x,threshold=(uint32_t)(-n)%n;do{x=random_word(s);}while(x<threshold);return x%n;}
int slay_key(unsigned q){return q>=SLAY_FIRST&&q<SLAY_FIRST+SLAY_PAIRS;}
SlayStatus *slay_status(Slay*r,uint32_t id){for(unsigned i=0;i<r->count;i++)if(r->state.ids[i]==id)return r->state.cards+i;return NULL;}
int slay_save(Slay*r){
 char tmp[280];snprintf(tmp,sizeof(tmp),"%s.tmp",r->path);FILE*f=fopen(tmp,"wb");if(!f)return -1;
 uint32_t h=hash(&r->state,sizeof(r->state));int bad=fwrite(&h,4,1,f)!=1||fwrite(&r->state,sizeof(r->state),1,f)!=1;
 if(fflush(f)||fsync(fileno(f)))bad=1;
 if(fclose(f))bad=1;
#ifdef _WIN32
 if(!bad&&!MoveFileExA(tmp,r->path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))bad=1;
#else
 if(!bad&&rename(tmp,r->path))bad=1;
#endif
 if(bad)remove(tmp);
 return bad?-1:0;
}
static int commit(Slay*r,const SlayState*before){if(!slay_save(r))return 0;r->state=*before;return -1;}
static int choose(Slay*r,uint32_t*s,unsigned rarity,unsigned element,unsigned*index){
 unsigned pool[SLAY_CARDS],n=0;for(unsigned i=0;i<r->count;i++)if(!r->state.cards[i].owned&&r->catalog[i].rarity==rarity&&(!element||r->catalog[i].element==element))pool[n++]=i;
 if(!n)return -1;
 *index=pool[pick(s,n)];r->state.cards[*index].owned=1;return 0;
}
int slay_new(Slay*r,uint32_t seed){
 if(!seed)return -1;
 /* Capacity covers every possible draw, not just the chosen seed. */
 unsigned capacity[7]={0},elements[8]={0};
 for(unsigned i=0;i<r->count;i++){
  const SlayCard*c=r->catalog+i;
  if(!c->id||c->rarity<1||c->rarity>6||c->element<1||c->element>7)return -2;
  for(unsigned j=0;j<i;j++)if(r->catalog[j].id==c->id)return -2;
  capacity[c->rarity]++;if(c->rarity==4)elements[c->element]++;
 }
 if(capacity[4]<19||capacity[5]<15||capacity[6]<15)return -2;
 for(unsigned e=1;e<=7;e++)if(!elements[e])return -2;
 SlayState before=r->state;uint32_t run=before.run+1;
 memset(&r->state,0,sizeof(r->state));SlayState*s=&r->state;s->magic=0x534c4159;s->version=3;s->content=4;s->seed=seed;s->run=run?run:1;s->count=r->count;
 uint32_t rewards=seed^0x967a271du,enemies=seed^0x12bd43c9u;if(!rewards)rewards=1;if(!enemies)enemies=1;
 for(unsigned i=0;i<r->count;i++){s->ids[i]=r->catalog[i].id;s->cards[i].owned=r->catalog[i].rarity<=3;}
 for(unsigned e=1;e<=7;e++){unsigned k;if(choose(r,&rewards,4,e,&k)){r->state=before;return -2;}}
 SlayStatus initial[SLAY_CARDS];memcpy(initial,s->cards,sizeof(initial));
 for(unsigned q=0;q<SLAY_PAIRS-1;q++)for(unsigned j=0;j<3;j++){
  unsigned tier=q<4?4:q<9?5:6,k;
  if(choose(r,&rewards,tier,0,&k)){r->state=before;return -2;}
  s->rewards[q][j]=s->ids[k];
 }
 memcpy(s->cards,initial,sizeof(initial));
 for(unsigned f=0;f<SLAY_FLOORS;f++)s->floors[f]=(SlayFloor){pick(&enemies,4),1+pick(&enemies,7)};
 return commit(r,&before);
}
static int valid(Slay*r){
 SlayState*s=&r->state;if(s->magic!=0x534c4159||s->version!=3||s->content!=4||!s->seed||!s->run||s->count!=r->count||s->checkpoint>SLAY_PAIRS||s->active>1||s->ended>1||s->ascension>7||s->party_limit>2||s->use_once>1||s->no_heal>1||s->inherit>1||s->party_count>3)return 0;
 if(!isfinite(s->seconds)||s->seconds<0||!isfinite(s->damage)||s->damage<0||!isfinite(s->healing)||s->healing<0)return 0;
 if(!isfinite(s->attempt_seconds)||s->attempt_seconds<0||!isfinite(s->attempt_damage)||s->attempt_damage<0||!isfinite(s->attempt_healing)||s->attempt_healing<0)return 0;
 if(s->active&&(!s->started||s->ended||s->checkpoint>=SLAY_PAIRS||!s->request||!s->party_count))return 0;
 for(unsigned i=0;i<r->count;i++){SlayStatus*c=s->cards+i;if(s->ids[i]!=r->catalog[i].id||c->owned>1||c->used>2||c->dead>1||c->seen>1||c->hp<0||c->mp<0)return 0;}
 for(unsigned i=0;i<SLAY_REWARDS;i++){
  unsigned id=s->rewards[i/3][i%3];SlayStatus*c=slay_status(r,id);if(!c)return 0;
  for(unsigned j=0;j<i;j++)if(id==s->rewards[j/3][j%3])return 0;
  if(i/3<s->checkpoint&&!c->owned)return 0;
 }
 for(unsigned i=0;i<s->party_count;i++){
  SlayStatus*c=slay_status(r,s->party[i]);if(!c||!c->owned||!c->used)return 0;
  for(unsigned j=0;j<i;j++)if(s->party[j]==s->party[i])return 0;
 }
 for(unsigned f=0;f<SLAY_FLOORS;f++)if(s->floors[f].enemy>=4||s->floors[f].element<1||s->floors[f].element>7)return 0;
 return 1;
}
int slay_open(Slay*r,const char*path,const SlayCard*catalog,unsigned count,uint32_t seed){
 if(!r||!catalog||!count||count>SLAY_CARDS||strlen(path)>=sizeof(r->path))return -1;
 memset(r,0,sizeof(*r));strcpy(r->path,path);r->catalog=catalog;r->count=count;
 FILE*f=fopen(path,"rb");if(!f)return errno==ENOENT?slay_new(r,seed):-1;
 uint32_t h;int ok=fread(&h,4,1,f)==1&&fread(&r->state,sizeof(r->state),1,f)==1&&fgetc(f)==EOF;fclose(f);
 if(!ok||h!=hash(&r->state,sizeof(r->state)))return -1;
 if(!valid(r))return -1;
 if(r->state.active){SlayState before=r->state;r->state.active=0;r->state.attempt_seconds=r->state.attempt_damage=r->state.attempt_healing=0;return commit(r,&before);}return 0;
}
int slay_rules(Slay*r,unsigned a,unsigned p,unsigned h,unsigned inherit,unsigned once){
 if(r->state.started||a>7||p>2||h>1||inherit>1||once>1)return -1;
 SlayState before=r->state;
 r->state.ascension=a;r->state.party_limit=p;r->state.use_once=once;r->state.no_heal=h;r->state.inherit=inherit;return commit(r,&before);
}
int slay_begin(Slay*r,unsigned q,const uint32_t*ids,unsigned n,unsigned request){
 SlayState*s=&r->state;if(s->active||s->ended||s->checkpoint>=SLAY_PAIRS||q!=SLAY_FIRST+s->checkpoint||!request||request<=s->last_request||!n||n>(s->party_limit?s->party_limit:3u))return -1;
 for(unsigned i=0;i<n;i++){SlayStatus*c=slay_status(r,ids[i]);if(!slay_card_available(c,slay_use_limit(s)))return -2;for(unsigned j=0;j<i;j++)if(ids[j]==ids[i])return -2;}
 SlayState before=*s;s->active=1;s->started=1;s->request=request;s->party_count=n;memset(s->party,0,sizeof(s->party));
 for(unsigned i=0;i<n;i++){s->party[i]=ids[i];slay_status(r,ids[i])->used++;}
 s->attempt_seconds=s->attempt_damage=s->attempt_healing=0;return commit(r,&before);
}
int slay_dead(Slay*r,uint32_t id){SlayStatus*c=slay_status(r,id);if(!r->state.active||!c||!c->owned)return -1;if(c->dead)return 0;SlayState before=r->state;c->dead=1;c->seen=1;c->hp=0;return commit(r,&before);}
int slay_finish(Slay*r,unsigned request,unsigned clear){
 SlayState*s=&r->state;if(!s->active)return request==s->last_request?0:-1;if(request!=s->request||clear>1)return -1;SlayState before=*s;
 s->active=0;s->last_request=request;s->last_outcome=clear;s->last_quest=SLAY_FIRST+s->checkpoint;memset(s->last_rewards,0,sizeof(s->last_rewards));
 if(clear){
  s->seconds+=s->attempt_seconds;s->damage+=s->attempt_damage;s->healing+=s->attempt_healing;
  if(s->checkpoint<SLAY_PAIRS-1)for(unsigned j=0;j<3;j++){unsigned id=s->rewards[s->checkpoint][j];slay_status(r,id)->owned=1;s->last_rewards[j]=id;}
  s->checkpoint++;if(s->checkpoint==SLAY_PAIRS)s->ended=1;
 }
 s->attempt_seconds=s->attempt_damage=s->attempt_healing=0;return commit(r,&before);
}
CastleFactors slay_factors(unsigned a){CastleFactors f={10000,10000,10000,10000,10000,0};switch(a){case 1:f.enemy_hp=15000;f.boss_hp=12500;break;case 2:f.initial_hp=7500;break;case 3:f.initial_mp=5000;break;case 4:f.enemy_hp=20000;f.boss_hp=15000;break;case 5:f.initial_hp=5000;break;case 6:f.initial_mp=5000;f.mp_cap=120;break;case 7:f.enemy_atk=15000;break;}return f;}
CastleResources slay_resources(Slay*r,uint32_t id,int hp,int mp){
 CastleFactors f=slay_factors(r->state.ascension);CastleResources v={castle_scale_value(hp,f.initial_hp,1),castle_scale_value(mp,f.initial_mp,0)};
 if(f.mp_cap&&v.mp>(int)f.mp_cap)v.mp=(int)f.mp_cap;
 SlayStatus*c=slay_status(r,id);
 if(c&&r->state.inherit&&c->seen){if(v.hp>c->hp)v.hp=c->hp;if(v.mp>c->mp)v.mp=c->mp;}return v;
}
void slay_hp_event(Slay*r,uint32_t id,int before,int after){
 if(!r->state.active||!slay_status(r,id))return;
 if(before<0)before=0;
 if(after<0)after=0;
 if(after<before)r->state.attempt_damage+=before-after;else r->state.attempt_healing+=after-before;
}
void slay_resources_observe(Slay*r,uint32_t id,int hp,int mp){SlayStatus*c=slay_status(r,id);if(!c||!r->state.active)return;c->seen=1;c->hp=hp>0?hp:0;c->mp=mp>0?mp:0;}
