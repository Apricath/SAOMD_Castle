// Slay state is deliberately separate from the legacy Castle V4 byte layout.
#include "rogue/rogue.h"
#include "rogue/entrance_rules.h"
#include "rogue/result_rules.h"
#include <rogue_catalog.h>
#include <rogue_encounters.h>
#include "rogue/encounter_rules.h"
static Slay slay;
static int slay_loaded,slay_error;
static CastleResult slay_last_result;
static unsigned slay_test_run,slay_test_checkpoint;
static unsigned slay_seed(void){
 unsigned seed=0;FILE*f=fopen("/dev/urandom","rb");
 if(f){if(fread(&seed,4,1,f)!=1)seed=0;fclose(f);}
 return seed?seed:((unsigned)time(NULL)^(unsigned)getpid()^0x73514a91u);
}
static int slay_ready(void){
 if(slay_loaded)return !slay_error;
 slay_loaded=1;char path[256];snprintf(path,sizeof(path),"%s",state_path);
 char*p=strrchr(path,'/');if(!p){slay_error=1;return 0;}strcpy(p+1,"slay-castle-v3.bin");
 slay_error=slay_open(&slay,path,slay_catalog,sizeof(slay_catalog)/sizeof(*slay_catalog),slay_seed())!=0;
 strcpy(p+1,"slay-test-origin-v4.bin");
 if(!slay_error&&access(path,F_OK)==0){
  Slay*origin=calloc(1,sizeof(*origin));
  if(!origin||slay_open(origin,path,slay_catalog,sizeof(slay_catalog)/sizeof(*slay_catalog),1))slay_error=1;
  else {slay_test_run=origin->state.run;slay_test_checkpoint=origin->state.checkpoint;}
  free(origin);
 }
 LOG("SLAY load error=%d run=%u seed=%u checkpoint=%u",slay_error,slay.state.run,slay.state.seed,slay.state.checkpoint);
 return !slay_error;
}
static unsigned slay_master(unsigned user){return tag_character(gamebase,tag_owned_character(gamebase,user)).master_id;}
static unsigned slay_frontier(void){
 if(!slay_ready()||slay.state.ended||slay.state.checkpoint>=SLAY_PAIRS)return 0;
 if(slay_test_run&&(slay.state.run!=slay_test_run||slay.state.checkpoint!=slay_test_checkpoint))return 0;
 return SLAY_FIRST+slay.state.checkpoint;
}
static unsigned rogue_current(CastleEngine*e,unsigned event,unsigned key){return event==SLAY_EVENT?(slay_key(key)?slay_frontier():0):castle_current(e,event,key);}
static unsigned rogue_frontier(CastleEngine*e,unsigned event){return event==SLAY_EVENT?slay_frontier():castle_frontier(e,event);}
static unsigned rogue_resume(CastleEngine*e,unsigned event){return event==SLAY_EVENT?slay_frontier():castle_resume_quest(e,event);}
static unsigned rogue_entry(CastleEngine*e,unsigned event,unsigned key){return event==SLAY_EVENT?(slay_key(key)?slay_frontier():0):castle_resume_entry(e,event,key);}
static unsigned rogue_floor(CastleEngine*e,unsigned event){return event==SLAY_EVENT?(slay_ready()?slay.state.checkpoint*2:0):castle_cleared_floor(e,event);}
static int rogue_unlocked(CastleEngine*e,unsigned event,unsigned key){
 if(event!=SLAY_EVENT)return castle_unlocked(e,event,key);
 unsigned frontier=slay_frontier();
 // Native section buttons use the last pair as descriptor. Entering still
 // routes through rogue_current to the saved frontier, never skips floors.
 return slay_entrance_unlocked(frontier,key);
}
static CastleCardStatus rogue_status(CastleEngine*e,unsigned key,CastleCard card){
 if(!slay_key(key))return castle_card_status(e,key,card);
 SlayStatus*c=slay_ready()?slay_status(&slay,slay_master(card.id)):NULL;
 return c&&c->owned?(CastleCardStatus){c->used,c->dead}:(CastleCardStatus){2,0};
}
static CastleRules rogue_rules(CastleEngine*e,unsigned event){
 if(event!=SLAY_EVENT)return castle_rules(e,event);
 CastleRules r=castle_rules_default();if(slay_ready()){
  r.ascension=slay.state.ascension;r.max_party=slay.state.party_limit;r.card_use=slay.state.use_once?CASTLE_USE_TOWER:CASTLE_USE_DEFAULT;r.forbid_healing=slay.state.no_heal;
 }return r;
}
static CastleRules rogue_active_rules(CastleEngine*e){return active_event==SLAY_EVENT?rogue_rules(e,active_event):castle_active_rules(e);}
static int rogue_can_change(CastleEngine*e,unsigned event){return event==SLAY_EVENT?slay_ready()&&!slay.state.started:castle_can_change_rules(e,event);}
static int rogue_set_rules(CastleEngine*e,unsigned event,const CastleRules*r){
 if(event!=SLAY_EVENT)return castle_set_rules(e,event,r);
 if(!slay_ready())return CASTLE_STORAGE;
 if(slay.state.started)return CASTLE_RULES_FROZEN;
 return slay_rules(&slay,r->ascension,r->max_party,r->forbid_healing,slay.state.inherit,r->card_use!=0)?CASTLE_STORAGE:0;
}
static unsigned rogue_limit(CastleEngine*e,unsigned event){return event==SLAY_EVENT?slay_use_limit(&slay.state):castle_card_limit(e,event);}
static unsigned rogue_request(CastleEngine*e){
 if(active_event!=SLAY_EVENT)return castle_next_request(e);
 if(!slay_ready())return 0;
 unsigned n=slay.state.request>slay.state.last_request?slay.state.request:slay.state.last_request;return n+1;
}
static int rogue_begin(CastleEngine*e,unsigned event,unsigned key,const CastleCard*c,const CastleCardFacts*f,unsigned n,unsigned request,unsigned*why){
 if(event!=SLAY_EVENT)return castle_begin_checked(e,event,key,c,f,n,request,why);
 if(why)*why=0;if(!slay_ready())return CASTLE_STORAGE;
 uint32_t ids[3];if(n>3)return CASTLE_BAD_PARTY;
 for(unsigned i=0;i<n;i++)ids[i]=f[i].master_id;
 int rc=slay_begin(&slay,key,ids,n,request);
 if(!rc)slay_last_result=(CastleResult){0};
 return rc==-2?CASTLE_CARD_BLOCKED:rc?CASTLE_BAD_PARTY:0;
}
static int rogue_dead(CastleEngine*e,unsigned request,CastleCard c){
 if(active_event!=SLAY_EVENT)return castle_dead(e,request,c);
 return slay_ready()&&request==slay.state.request&&!slay_dead(&slay,slay_master(c.id))?0:CASTLE_STORAGE;
}
static int rogue_finish(CastleEngine*e,unsigned request,unsigned outcome,float seconds,unsigned deaths){
 if(active_event!=SLAY_EVENT)return castle_finish_scored(e,request,outcome,seconds,deaths);
 if(!slay_ready())return CASTLE_STORAGE;
 if(!slay.state.active)return request==slay.state.last_request?0:CASTLE_STALE;
 for(unsigned i=0;i<slay.state.party_count;i++){
  SlayStatus*c=slay_status(&slay,slay.state.party[i]);if(c&&c->dead)deaths=1;
 }
 CastleResult result=outcome==CASTLE_CLEAR?slay_result_scored(SLAY_FIRST+slay.state.checkpoint,seconds,deaths):(CastleResult){0};
 if(outcome==CASTLE_CLEAR&&!result.valid)return CASTLE_BAD_SAVE;
 if(slay_finish(&slay,request,outcome==CASTLE_CLEAR))return CASTLE_STORAGE;
 slay_last_result=result;return 0;
}
static CastleResult rogue_result(CastleEngine*e){
 if(active_event!=SLAY_EVENT)return castle_result(e);
 return slay_last_result;
}
static CastleScore rogue_score(CastleEngine*e,unsigned key){
 if(!slay_key(key))return castle_score(e,key);
 CastleScore s={0};if(slay_ready()&&key<SLAY_FIRST+slay.state.checkpoint){s.clears=1;s.rank=1;}return s;
}
static int rogue_reset(CastleEngine*e,unsigned event){
 if(event!=SLAY_EVENT)return castle_reset_all(e,event);
 if(slay_test_run)return CASTLE_BAD_QUEST;
 return slay_ready()&&!slay_new(&slay,slay_seed())?0:CASTLE_STORAGE;
}
static int rogue_section_reset(CastleEngine*e,unsigned event,unsigned key){return event==SLAY_EVENT?CASTLE_BAD_QUEST:castle_reset(e,event,key);}
static int slay_apply_encounters(void){
 if(!slay_ready())return 0;
#if defined(__arm__)
 char*m=((void*(*)(void))(gamebase+0x5fcc75))();const unsigned offset=0x58;
#else
 char*m=((void*(*)(void))(gamebase+0xba2034))();const unsigned offset=0xb0;
#endif
 unsigned char*raw=*(unsigned char**)(m+offset);size_t size=*(size_t*)(m+offset+sizeof(void*));
 if(!raw||size!=SLAY_STAGE_BYTES){slay_error=1;LOG("SLAY unexpected stage buffer size=%zu",size);return 0;}
 for(unsigned i=0;i<sizeof(slay_spawn_offsets)/sizeof(*slay_spawn_offsets);i++){
  const unsigned*p=slay_spawn_offsets[i];const SlayEncounter*encounter=slay_encounter_for(&slay.state,p[0]);
  if(!encounter){slay_error=1;return 0;}
  unsigned values[]={encounter->ai,encounter->mode,encounter->id};
  for(unsigned j=0;j<3;j++)memcpy(raw+p[j+1],values+j,4);
  raw[p[4]]=(unsigned char)encounter->kind;
 }return 1;
}
#define castle_current rogue_current
#define castle_frontier rogue_frontier
#define castle_resume_quest rogue_resume
#define castle_resume_entry rogue_entry
#define castle_cleared_floor rogue_floor
#define castle_unlocked rogue_unlocked
#define castle_card_status rogue_status
#define castle_rules rogue_rules
#define castle_active_rules rogue_active_rules
#define castle_can_change_rules rogue_can_change
#define castle_set_rules rogue_set_rules
#define castle_card_limit rogue_limit
#define castle_next_request rogue_request
#define castle_begin_checked rogue_begin
#define castle_dead rogue_dead
#define castle_finish_scored rogue_finish
#define castle_result rogue_result
#define castle_score rogue_score
#define castle_reset_all rogue_reset
#define castle_reset rogue_section_reset
