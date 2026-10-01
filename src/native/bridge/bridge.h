// Castle integration for the two original client ABIs.
#include "castle/state.h"
#include "castle/migration_backup.h"
#include <contract.h>
#include <rogue_contract.h>
static CastleEngine *engine;
static uint32_t active_event,active_quest,active_request;
static int state_error;
static uint32_t result_party[10];
static int result_party_valid;
static const CastleQuest *bridge_quest(uint32_t event,uint32_t key){
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)
  if(castle_quests[i].key==key&&castle_plans[castle_quests[i].plan].event==event)return &castle_quests[i];
 return NULL;
}
static uint32_t display_progress(uint32_t event,uint32_t key);
static unsigned pending_floor,pending_event;
static int reset_all_intent;
static uint32_t reset_full_refresh;
static uint32_t replay_event,replay_quest,reset_refresh_quest;
static void *reset_dialog;
static char state_path[192];
static int save_state(const void *p,size_t size,void *ctx){
 (void)ctx;char temp[256];snprintf(temp,sizeof(temp),"%s.tmp",state_path);
 FILE*f=fopen(temp,"wb");if(!f)return 1;
 int fail=fwrite(p,1,size,f)!=size;
 if(fflush(f)||fsync(fileno(f)))fail=1;
 if(fclose(f))fail=1;
 if(!fail&&rename(temp,state_path))fail=1;
 return fail;
}
// Mailbox contains values only; no native UI pointers cross threads.
static void emit_castle_request(unsigned event,const char *action,unsigned key){
 char path[256];snprintf(path,sizeof(path),"%s",state_path);char*s=strrchr(path,'/');if(!s)return;
 strcpy(s+1,"castle-settings-request.txt");char tmp[280];snprintf(tmp,sizeof(tmp),"%s.tmp",path);
 FILE*f=fopen(tmp,"w");if(!f){LOG("CASTLE MENU request open failed");return;}
 if(action&&!strncmp(action,"confirmed ",10))fprintf(f,"%s\n",action);
 else if(action){fprintf(f,"%s %u",action,event);if(key)fprintf(f," %u",key);fprintf(f,"\n");}
 else{
  fprintf(f,"%u\n",event);
  for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++){
   const CastleQuest*q=&castle_quests[i];if(castle_plans[q->plan].event==event)fprintf(f,"%u %u %u\n",q->key,q->first_floor,q->last_floor);
  }
 }
 int fail=fflush(f);if(fsync(fileno(f)))fail=1;if(fclose(f))fail=1;if(!fail)fail=rename(tmp,path);
 LOG("CASTLE MENU action=%s event=%u quest=%u result=%d",action?action:"settings",event,key,fail);
}
static void ensure_state(void){
 if(engine||state_error)return;
 if(!state_path[0]){
  char package[80]={0};FILE*p=fopen("/proc/self/cmdline","r");if(p){fread(package,1,sizeof(package)-1,p);fclose(p);}
  snprintf(state_path,sizeof(state_path),"/data/data/%s/files/castle-r4-state.bin",package);
 }
 FILE*f=fopen(state_path,"rb");void *data=NULL;size_t size=0;
 if(f){
  if(fseek(f,0,SEEK_END)){fclose(f);state_error=1;return;}
  long n=ftell(f);rewind(f);
  if(n<=0||n>=2000000){fclose(f);state_error=1;return;}
  size=(size_t)n;data=malloc(size);
  if(!data||fread(data,1,size,f)!=size){free(data);fclose(f);state_error=1;return;}
  fclose(f);
 }else if(errno!=ENOENT){state_error=1;return;}
 engine=castle_create(data,size,save_state,NULL);
 if(engine&&castle_backup_legacy(state_path,data,size)){
  free(data);castle_destroy(engine);engine=NULL;state_error=1;
  LOG("Legacy state backup failed; migration blocked");return;
 }
 free(data);
 if(engine){int result=castle_recover(engine);LOG("State recovery=%d",result);if(result)state_error=1;
  char mark[256],preset[256];
  // Use the containing directory, not a child path through the save file.
  snprintf(mark,sizeof(mark),"%s",state_path);char*slash=strrchr(mark,'/');if(slash)strcpy(slash+1,"castle-test-mode");
  snprintf(preset,sizeof(preset),"%s",mark);slash=strrchr(preset,'/');if(slash)strcpy(slash+1,"castle-test-preset.txt");
  if(!state_error&&access(mark,F_OK)==0){
   FILE*p=fopen(preset,"r");if(p){unsigned event=0,key=0;int completed=0;
    int count=fscanf(p,"%u %u %d",&event,&key,&completed);fclose(p);
    int rc=count==3?castle_test_prepare(engine,event,key,completed):CASTLE_BAD_SAVE;
    LOG("TEST PRESET event=%u quest=%u completed=%d result=%d",event,key,completed,rc);
    if(rc||unlink(preset))state_error=1;
   }
   LOG("TEST SLOT active; synthetic progress excluded from formal save");
  }
  snprintf(preset,sizeof(preset),"%s",state_path);slash=strrchr(preset,'/');if(slash)strcpy(slash+1,"castle-menu-action.txt");
  if(!state_error){FILE*p=fopen(preset,"r");if(p){
   char action[16]={0};unsigned event=0,key=0;int count=fscanf(p,"%15s %u %u",action,&event,&key);fclose(p);
   int rc=CASTLE_BAD_QUEST;
   if(count==2&&!strcmp(action,"reset"))rc=castle_reset_all(engine,event);
   if(count==3&&!strcmp(action,"replay")&&bridge_quest(event,key)&&!castle_current(engine,event,key))rc=castle_reset(engine,event,key);
   LOG("CASTLE MENU apply action=%s event=%u quest=%u result=%d",action,event,key,rc);
   if(rc||unlink(preset))state_error=1;
  }}
 }
 else {state_error=1;LOG("Invalid state; Castle entry blocked");}
}
static uint32_t *map_value(void *map,const char *key){
 uintptr_t*m=map;if(!m||m[3]>256)return NULL;
 uintptr_t *node=(uintptr_t*)m[2];
 for(unsigned n=0;node&&n<m[3];n++,node=(uintptr_t*)node[0])
  if(!strcmp(cppstr(node+2),key))return (uint32_t*)((char*)node+(sizeof(void*)==4?24:40));
 return NULL;
}
static uint32_t map_int(void *map,const char *key){uint32_t*v=map_value(map,key);return v&&(v[2]==2||v[2]==3)?v[0]:0;}
static float map_seconds(void *map){
 uint32_t *v=map_value(map,"elapsed_time");if(!v)return -1;
 if(v[2]==6){float seconds;memcpy(&seconds,v,4);return seconds;}
 if(v[2]==7){double seconds;memcpy(&seconds,v,8);return (float)seconds;}
 if(v[2]==2||v[2]==3)return (float)(int32_t)v[0];
 return -1;
}
#include "abi.h"
#include "castle/tag_facts.h"
static uint32_t entry_denial;
static void *tag_owned_character(uintptr_t base,uint32_t id){
 const char*api=((void*(*)(void))(base+A_API))();
 uintptr_t begin=*(const uintptr_t*)(api+O_CHARS),end=*(const uintptr_t*)(api+O_CHARS+sizeof(void*));
 if(end<begin||(end-begin)%sizeof(void*)||end-begin>10000*sizeof(void*))return NULL;
 for(uintptr_t at=begin;at<end;at+=sizeof(void*)){
  void *ch=*(void**)at;
  if(ch&&*(uint32_t*)((char*)ch+O_CARD_ID)==id)return ch;
 }
 return NULL;
}
#if defined(__arm__)
static unsigned char *fb_field(unsigned char *table,unsigned field){
 unsigned char *vt=table-*(int32_t*)table;unsigned size=*(uint16_t*)vt;
 if(4+field*2+2>size)return NULL;
 unsigned offset=*(uint16_t*)(vt+4+field*2);return offset?table+offset:NULL;
}
static unsigned char *fb_target(unsigned char *table,unsigned field){
 unsigned char*p=fb_field(table,field);return p?p+*(uint32_t*)p:NULL;
}
static void probe_stage(uintptr_t base,uint32_t quest){
 char*master=((void*(*)(void))(base+0x5fcc75))();
 unsigned char*raw=*(unsigned char**)(master+0x58);unsigned size=*(unsigned*)(master+0x5c);
 LOG("MASTER stage bytes=%u head=%08x quest=%u",size,raw?*(unsigned*)raw:0,quest);
 if(!raw||size<16)return;unsigned char*root=raw+*(uint32_t*)raw;
 unsigned char*groups=fb_target(root,1);if(!groups)return;
 for(unsigned i=0;i<*(uint32_t*)groups;i++){
  unsigned char *p=groups+4+4*i,*g=p+*(uint32_t*)p,*key=fb_field(g,0);
  if(key&&*(uint32_t*)key==quest){
   unsigned char*rows=fb_target(g,1);if(!rows)return;
   for(unsigned j=0;j<*(uint32_t*)rows&&j<25;j++){
    p=rows+4+4*j;unsigned char*t=p+*(uint32_t*)p,*id=fb_field(t,0),*mobs=fb_target(t,9);
    LOG("MASTER stage=%u mobs=%u",id?*(uint32_t*)id:0,mobs?*(uint32_t*)mobs:0);
   }
  }
 }
}
#else
static void probe_stage(uintptr_t base,uint32_t quest){(void)base;(void)quest;}
#endif
static void *api_instance(uintptr_t base){return ((void*(*)(void))(base+A_API))();}
#include "rogue/bridge_state.h"
static uint32_t display_progress(uint32_t event,uint32_t key){
 (void)key;
 return castle_resume_quest(engine,event);
}
static void sync_characters(uintptr_t base){
 if(!engine||!active_event)return;
 char*api=api_instance(base);
 uintptr_t *first=*(uintptr_t**)(api+O_CHARS),*end=*(uintptr_t**)(api+O_CHARS+sizeof(void*));
 if(end<first||end-first>10000)return;
 for(;first!=end;first++){
  uint32_t *ch=(uint32_t*)*first;if(!ch)continue;CastleCard c={ch[O_CARD_ID/4],0};
  CastleCardStatus st=castle_card_status(engine,active_quest,c);
  CastleRules rules=castle_rules(engine,active_event);CastleCardFacts facts=tag_character(base,ch);
  unsigned limit=castle_card_limit(engine,active_event);uint32_t denial=castle_rules_card(&rules,&facts);
  ch[O_CARD_EVENT/4]=active_event;ch[O_CARD_USED/4]=denial?limit:st.used;ch[O_CARD_DEAD/4]=st.dead;ch[O_CARD_LIMIT/4]=limit;
 }
 uintptr_t *node=*(uintptr_t**)(api+O_EVENT_MAP+2*sizeof(void*));
 for(unsigned n=0;node&&n<2048;n++,node=(uintptr_t*)node[0]){
  if((*(uint32_t*)(node+2))==active_event){uint32_t*s=(uint32_t*)node[3];s[O_NEXT_QUEST/4]=display_progress(active_event,active_quest);s[O_CLEAR_FLOOR/4]=castle_cleared_floor(engine,active_event);LOG("Progress event=%u next=%u",active_event,s[O_NEXT_QUEST/4]);}
 }
}
static void sync_progress(uintptr_t base){
 if(!engine)return;
 uintptr_t *node=*(uintptr_t**)((char*)api_instance(base)+O_EVENT_MAP+2*sizeof(void*));
 for(unsigned n=0;node&&n<2048;n++,node=(uintptr_t*)node[0]){
  for(unsigned i=0;i<sizeof(castle_plans)/sizeof(castle_plans[0]);i++)if((*(uint32_t*)(node+2))==castle_plans[i].event){
   uint32_t *s=(uint32_t*)node[3];
   uint32_t key=(*(uint32_t*)(node+2))==active_event?active_quest:castle_plans[i].first;
   s[O_NEXT_QUEST/4]=display_progress(*(uint32_t*)(node+2),key);s[O_CLEAR_FLOOR/4]=castle_cleared_floor(engine,castle_plans[i].event);break;
  }
 }
}
// Event-list responses rebuild this map after the offline driver returns.
// Reapply saved Castle progress at the native status lookup used by the UI.
static void *castle_event_status(void *api,uint32_t event){
 ensure_state();
 uintptr_t *node=*(uintptr_t**)((char*)api+O_EVENT_MAP+2*sizeof(void*));
 while(node&&(*(uint32_t*)(node+2))!=event)node=(uintptr_t*)node[0];
 if(!node)return NULL;
 uint32_t *status=(uint32_t*)node[3];
 if(engine&&!state_error)for(unsigned i=0;i<sizeof(castle_plans)/sizeof(castle_plans[0]);i++){
  if(castle_plans[i].event!=event)continue;
  uint32_t key=event==active_event?active_quest:castle_plans[i].first;
  status[O_NEXT_QUEST/4]=display_progress(event,key);
  status[O_CLEAR_FLOOR/4]=castle_cleared_floor(engine,event);
  break;
 }
 return status;
}
static int bridge_before(int slot,uintptr_t base,void*map){
 ensure_state();
 if(slot==4&&result_party_valid){
  void *api=api_instance(base);
  void *party=((void*(*)(void*,unsigned))(base+A_PARTY))(api,result_party[0]);
  if(!party&&result_party[0]==100){
   party=((void*(*)(void*))(base+A_TEMP_PARTY))(api);
   if(party){memcpy(party,result_party,sizeof(result_party));LOG("Restored Castle result party id=%u",result_party[0]);}
  }
 }
 if(!engine||state_error){
  if(slot==3&&active_request)return CASTLE_STORAGE;
  if(slot==0){uint32_t event=map_int(map,"master_event_id");
   for(unsigned i=0;i<sizeof(castle_plans)/sizeof(castle_plans[0]);i++)if(castle_plans[i].event==event)return CASTLE_STORAGE;
  }
  return 0;
 }
 if(slot==3&&active_request){
  uint32_t *value=map_value(map,"character_status");
  if(value&&value[2]==10&&value[0]){
   uintptr_t *vec=(uintptr_t*)*(uintptr_t*)value;
   uint32_t *begin=(uint32_t*)vec[0],*end=(uint32_t*)vec[1];
   if(end>=begin&&end-begin<=4*32)for(uint32_t *v=begin;v<end;v+=4)if(v[2]==11&&v[0]){
    void *status=(void*)*(uintptr_t*)v;uint32_t id=map_int(status,"id");
    uint32_t *hp=map_value(status,"hp");
    if(active_event==SLAY_EVENT&&id&&hp&&(hp[2]==2||hp[2]==3)){
     uint32_t*mp=map_value(status,"mp");SlayStatus*c=slay_status(&slay,slay_master(id));
     slay_resources_observe(&slay,slay_master(id),(int32_t)hp[0],mp&&(mp[2]==2||mp[2]==3)?(int32_t)mp[0]:c?c->mp:0);
    }
    LOG("CHARACTER id=%u hpType=%u hpRaw=%u",id,hp?hp[2]:0,hp?hp[0]:0);
    if(id&&hp&&(hp[2]==2||hp[2]==3)&&(int32_t)hp[0]<=0){
     int result=castle_dead(engine,active_request,(CastleCard){id,0});LOG("DEATH id=%u result=%d",id,result);
     if(result&&result!=CASTLE_BAD_PARTY)state_error=1;
    }
   }
  }
  // DummyDriver invokes its success callback synchronously. Commit before that
  // callback can fetch results/rebuild the list; progression and trophies share
  // one atomic snapshot, never a second late write after the success event.
  if(state_error)return CASTLE_STORAGE;
  unsigned outcome=map_int(map,"quest_clear")==1?CASTLE_CLEAR:CASTLE_RETREAT;
  float seconds=map_seconds(map);
  int result=castle_finish_scored(engine,active_request,outcome,seconds,map_int(map,"dead_count"));
  CastleResult earned=castle_result(engine);
  LOG("SCORE SAVE quest=%u seconds=%.3f deaths=%u rank=%u mask=%u result=%d",active_quest,seconds,map_int(map,"dead_count"),earned.rank,earned.trophies,result);
  if(result)return result;
  const CastleQuest*q=bridge_quest(active_event,active_quest);
  if(q&&!q->next&&outcome==CASTLE_CLEAR){pending_event=active_event;pending_floor=q->last_floor;}
  active_request=0;sync_characters(base);sync_progress(base);
 }
 if(slot==1){
  uint32_t event=map_int(map,"master_event_id"),quest=map_int(map,"quest_key");
  uint32_t next=castle_current(engine,event,quest);
  if(bridge_quest(event,quest)&&!castle_unlocked(engine,event,quest))next=0;
  if(next){
   active_event=event;active_quest=next;map_value(map,"quest_key")[0]=next;
   void*game=((void*(*)(void))(base+A_GAME))();
   ((void(*)(void*,uint32_t))(base+A_INT_SET))((char*)game+O_GAME_QUEST,next);
   sync_characters(base);LOG("Route Castle %u requested=%u current=%u",event,quest,next);
  }
 }
 if(slot==0){
  entry_denial=0;
  uint32_t event=map_int(map,"master_event_id"),quest=map_int(map,"quest_key");
  result_party_valid=0;pending_floor=pending_event=0;reset_all_intent=0;reset_dialog=NULL;replay_event=replay_quest=0;
  if(!bridge_quest(event,quest)){
   for(unsigned i=0;i<sizeof(castle_plans)/sizeof(castle_plans[0]);i++)
    if(castle_plans[i].event==event)return CASTLE_BAD_QUEST;
   active_event=active_quest=0;return 0;
  }
  uint32_t next=castle_current(engine,event,quest);
  if(!next||!castle_unlocked(engine,event,quest))return CASTLE_BAD_QUEST;
  active_event=event;active_quest=next;
  map_value(map,"quest_key")[0]=active_quest;
  void*game=((void*(*)(void))(base+A_GAME))();
  ((void(*)(void*,uint32_t))(base+A_INT_SET))((char*)game+O_GAME_QUEST,active_quest);
  LOG("QUEST readback=%u",((unsigned(*)(void*))(base+A_UINT_GET))((char*)game+O_GAME_QUEST));
  LOG("STAGE before=%u",((unsigned(*)(void*))(base+A_UINT_GET))((char*)game+O_GAME_STAGE));
  ((void(*)(void*,uint32_t))(base+A_UINT_SET))((char*)game+O_GAME_STAGE,active_quest*100+1);
  if(active_event==SLAY_EVENT&&!slay_apply_encounters())return CASTLE_STORAGE;
  probe_stage(base,active_quest);
  void*party=((void*(*)(void*,unsigned))(base+A_PARTY))(api_instance(base),map_int(map,"party_id"));
  if(!party){LOG("No party found");return CASTLE_BAD_PARTY;}
  unsigned *ids=(unsigned*)((char*)party+0x10);CastleCard cards[3];CastleCardFacts facts[3];uint32_t count=0;
  for(int i=0;i<3;i++)if(ids[i]){
   facts[count]=tag_character(base,tag_owned_character(base,ids[i]));
   cards[count++]=(CastleCard){ids[i],0};
  }
  uint32_t request=castle_next_request(engine);
  entry_denial=0;
  int result=castle_begin_checked(engine,active_event,active_quest,cards,facts,count,request,&entry_denial);
  LOG("ENTRY quest=%u party=%u,%u,%u request=%u result=%d",active_quest,ids[0],ids[1],ids[2],request,result);
  if(result)return result;
  active_request=request;
  memcpy(result_party,party,sizeof(result_party));result_party_valid=1;
 }
 // Reset endpoint carries no map; the selected section comes from configure_castle.
 if(slot==2&&active_event){
  int full=reset_all_intent;
  int replay=!full&&replay_event==active_event&&replay_quest==active_quest&&
             bridge_quest(active_event,active_quest)&&!castle_current(engine,active_event,active_quest);
  int result=full?castle_reset_all(engine,active_event):castle_reset(engine,active_event,active_quest);
  LOG("RESET all=%d result=%d",reset_all_intent,result);reset_all_intent=0;reset_dialog=NULL;pending_floor=pending_event=0;
  replay_event=replay_quest=0;
  if(result){reset_full_refresh=reset_refresh_quest=0;return result;}
  reset_full_refresh=(full||replay)?active_event:0;
  reset_refresh_quest=replay?castle_current(engine,active_event,active_quest):0;
  active_quest=full?castle_frontier(engine,active_event):castle_current(engine,active_event,active_quest);
 }
 return 0;
}
static void bridge_probe(int slot,uintptr_t base,void *map){
 (void)map;
 if(slot==2)reset_full_refresh=0;
 if(slot==4)result_party_valid=0;
 if(slot==1||slot==0||slot==2||slot==3)sync_characters(base);
 if(slot==1||slot==2||slot==3||slot==5)sync_progress(base);
}
static void reject_entry(void*callback){
 uintptr_t *fn=*(uintptr_t**)((char*)callback+O_CALLBACK);if(!fn)return;
 uintptr_t empty_map[6]={0,0,0,0,0x3f800000,0};
 unsigned char no=0;int code=0;uintptr_t response=0;
 const char *message=entry_denial?tag_reason(entry_denial):"Clear the preceding section first. Check card uses, or reset the Castle.";
 uintptr_t string[3]={((strlen(message)+16)&~(uintptr_t)15)|1,strlen(message),(uintptr_t)message};
 ((void(*)(void*,void*,void*,void*,void*,void*))((uintptr_t*)fn[0])[6])(fn,empty_map,&code,&no,string,&response);
}
static void reject_save(void*callback){
 uintptr_t *fn=*(uintptr_t**)((char*)callback+O_CALLBACK);if(!fn)return;
 unsigned char no=0;unsigned response=0;
 const char *message="Castle progress could not be saved. Export logs before restarting.";
 uintptr_t string[3]={((strlen(message)+1+15)&~(uintptr_t)15)|1,strlen(message),(uintptr_t)message};
 ((void(*)(void*,void*,void*,void*))((uintptr_t*)fn[0])[6])(fn,&no,string,&response);
}
static void (*update_original)(void*,float);
#include "castle/battle_rules.h"
static uint32_t watched_request,watched_stage,transition_stage,seen_alive[3];
static float clear_delay,exit_log_delay;
#include <exits.h>
#include "battle/player_position.h"
static void update_castle(void *scene,float dt){
 update_original(scene,dt);
 if(!engine||state_error||!active_request)return;
 if(watched_request!=active_request){
  watched_request=active_request;watched_stage=transition_stage=0;clear_delay=0;
  memset(seen_alive,0,sizeof(seen_alive));
 }
 char*game=((void*(*)(void))(gamebase+A_GAME))();
 uint32_t quest=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_QUEST);
 if(quest!=active_quest)return;
 char*manager=((void*(*)(void))(gamebase+A_BATTLE))();
 uint32_t rule_current_stage=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_STAGE);
 int rule_ready=read_state_byte(gamebase,game+O_GAME_STATE,1)==2&&!read_state_byte(gamebase,manager+O_PAUSED,0);
 if(active_event==SLAY_EVENT&&rule_ready&&dt>0&&dt<1)slay.state.attempt_seconds+=dt;
 float rightmost_alive=-1.0f;
 uintptr_t *first=*(uintptr_t**)(manager+O_OBJECTS),*end=*(uintptr_t**)(manager+O_OBJECTS+sizeof(void*));
 if(end>=first&&end-first<4096)for(;first!=end;first++){
  char*p=(char*)*first;if(!p)continue;uintptr_t *vt=*(uintptr_t**)p;if(!vt)continue;
  if(((int(*)(void*,int))vt[3])(p,8)!=1)continue;
  uint32_t id=((unsigned(*)(void*))(gamebase+A_UINT_GET))(p+O_PLAYER_ID);
  int hp=((int(*)(void*))(gamebase+A_INT_GET))(p+O_HP);
  if(!id)continue;
  if(rule_ready){rule_player_ready(p,id,rule_current_stage);hp=rule_int(p,O_HP);
   if(active_event==SLAY_EVENT)slay_resources_observe(&slay,slay_master(id),hp,rule_int(p,RULE_MP));
  }
  // These are BattlePlayer entities, NOT cocos2d display Nodes. Rendering's
  // BattleObject::update reads world position and visibility from these fields.
  // Never call Node vtable slots on a BattlePlayer (slot 96 changes actions).
  float x=castle_player_x((const unsigned char*)p,hp,sizeof(void*));
  if(x>rightmost_alive)rightmost_alive=x;
#ifdef CASTLE_TEST_FIXTURE
  // Emulator-only death fixture: the file contains one selected card ID.
  // Set its HP to 1; a genuine enemy hit still drives the death lifecycle.
  if(hp>1){
   static unsigned tick; if(++tick%30==0){
    char path[256];snprintf(path,sizeof(path),"%s.hp-one",state_path);
    FILE*f=fopen(path,"r");unsigned selected=0;
    if(f){int parsed=fscanf(f,"%u",&selected);fclose(f);
     if(parsed==1&&selected==id){
      ((void(*)(void*,int))(gamebase+A_INT_SET))(p+O_HP,1);
      unlink(path);LOG("TEST FIXTURE HP=1 card=%u",id);
     }
    }
   }
  }
#endif
  int found=-1,empty=-1;
  for(unsigned i=0;i<3;i++){
   if(seen_alive[i]==id)found=(int)i;
   if(!seen_alive[i]&&empty<0)empty=(int)i;
  }
  if(hp>0&&found<0&&empty>=0)seen_alive[empty]=id;
  if(hp<=0&&found>=0){
   int result=castle_dead(engine,active_request,(CastleCard){id,0});
   LOG("BATTLE DEATH id=%u result=%d",id,result);seen_alive[found]=0;
   if(result&&result!=CASTLE_BAD_PARTY)state_error=1;
  }
 }
 if(active_event==SLAY_EVENT){static float save_delay;save_delay+=dt;if(save_delay>=1){save_delay=0;if(slay_save(&slay))state_error=1;}}
 uint32_t stage=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_STAGE);
 if(stage!=watched_stage){watched_stage=stage;clear_delay=exit_log_delay=0;LOG("BATTLE stage=%u",stage);}
 const CastleQuest *q=NULL;
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)if(castle_quests[i].key==quest){q=&castle_quests[i];break;}
 if(!q||stage<quest*100+1||stage>=quest*100+q->last_floor-q->first_floor+1)return;
 int state=read_state_byte(gamebase,game+O_GAME_STATE,1);
 int clear=read_state_byte(gamebase,game+O_GAME_CLEAR,0);
 int paused=read_state_byte(gamebase,manager+O_PAUSED,0);
 if(state!=2||!clear||paused||transition_stage==stage){clear_delay=0;return;}
 float width=slay_key(quest)?SLAY_ARENA_WIDTH:0;
 for(unsigned i=0;i<sizeof(castle_exits)/sizeof(castle_exits[0]);i++)if(castle_exits[i].stage==stage){width=castle_exits[i].width;break;}
 if(exit_log_delay<=0){LOG("CASTLE WAIT EXIT stage=%u x=%.1f width=%.1f",stage,rightmost_alive,width);exit_log_delay=5.0f;}
 if(dt>0&&dt<1)exit_log_delay-=dt;
 // Use the map boundary, not the camera edge. The final 64 world units form
 // the exit strip, allowing for the character's collision radius at the wall.
 if(width<=128.0f||rightmost_alive<width-64.0f){clear_delay=0;return;}
 if(dt>0&&dt<1)clear_delay+=dt;
 if(clear_delay<0.15f)return;
 transition_stage=stage;clear_delay=0;
 LOG("CASTLE EXIT stage=%u next=%u x=%.1f width=%.1f",stage,stage+1,rightmost_alive,width);
 // The client's own next-floor event handles loading, stage ID, and party state.
 ((void(*)(void*,int))(gamebase+A_NEXT))(*(void**)((char*)scene+O_CONTROLLER),0);
}
static void (*configure_original)(void*,void*);
static void configure_castle(void *game,void *descriptor){
 ensure_state();uint32_t *d=descriptor;
 if(engine&&!state_error&&d){
  uint32_t event=d[O_DESCRIPTOR_EVENT/4],requested=d[0],next=castle_current(engine,event,requested);
  if(bridge_quest(event,requested)&&!castle_unlocked(engine,event,requested))next=0;
  if(bridge_quest(event,requested)){
   active_event=event;active_quest=next?next:requested;
   if(event==SLAY_EVENT&&!slay_apply_encounters())state_error=1;
  }else active_event=active_quest=0;
  if(next){
   void *current=((void*(*)(void*,unsigned,unsigned))(gamebase+A_GET_QUEST))(api_instance(gamebase),next,0);
   if(current){descriptor=current;active_event=event;active_quest=next;
    LOG("CONFIGURE event=%u requested=%u next=%u",event,requested,next);sync_characters(gamebase);
   }
  }
 }
 configure_original(game,descriptor);
}
static void absolute_jump(unsigned char *code,uintptr_t target){
#if defined(__arm__)
 memcpy(code,"\xdf\xf8\x00\xf0",4);memcpy(code+4,&target,4);
#else
 uint32_t ldr=0x58000050,br=0xd61f0200;
 memcpy(code,&ldr,4);memcpy(code+4,&br,4);memcpy(code+8,&target,8);
#endif
}
static void *hook_function(uintptr_t address,void *replacement,const unsigned char *expected,unsigned length){
 unsigned char *entry=(unsigned char*)address;
 if(memcmp(entry,expected,length)){LOG("Unknown UI prologue %p",entry);return NULL;}
 unsigned char *code=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 if(code==MAP_FAILED)return NULL;
 memcpy(code,entry,length);
 unsigned copied=length;
#if defined(__arm__)
 if(address==gamebase+0x6d18e4){
  // Relocate the LDR at +6; its later ADD r4,PC stays at the original PC.
  const unsigned char load[]={0xdf,0xf8,0x18,0x40};
  memcpy(code+6,load,4);memcpy(code+32,(void*)(gamebase+0x6d1e9c),4);
 }
 if(address==gamebase+0x750b50){
  // LDR r10 at +6; the later ADD r10,PC runs at its original address.
  const unsigned char load[]={0xdf,0xf8,0x18,0xa0};
  memcpy(code+6,load,4);memcpy(code+32,(void*)(gamebase+0x750c08),4);
 }
 if(address==gamebase+0xd0dfd0){
  const unsigned char call[]={0xdf,0xf8,0x04,0xc0,0xe0,0x47,0x01,0xe0};
  memcpy(code+4,call,8);uintptr_t retain=gamebase+0xdf63e9;
  memcpy(code+12,&retain,4);copied=16;
 }
#endif
 #if defined(__arm__)
 // LDR.W PC uses an aligned PC base. Its inline target must be word-aligned
 // even when the copied Thumb prologue ends on a halfword boundary.
 if(copied&2){uint16_t nop=0xbf00;memcpy(code+copied,&nop,2);copied+=2;}
 #endif
 uintptr_t continuation=address+length,original=(uintptr_t)code;
#if defined(__arm__)
 continuation|=1;original|=1;
#endif
 absolute_jump(code+copied,continuation);
 __builtin___clear_cache((char*)code,(char*)code+copied+16);
 if(mprotect(code,4096,PROT_READ|PROT_EXEC))return NULL;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=address&~((uintptr_t)page-1);
 size_t span=((address+length+page-1)&~((uintptr_t)page-1))-start;
 if(mprotect((void*)start,span,PROT_READ|PROT_WRITE|PROT_EXEC))return NULL;
 absolute_jump(entry,(uintptr_t)replacement);
 __builtin___clear_cache((char*)entry,(char*)entry+length);
 mprotect((void*)start,span,PROT_READ|PROT_EXEC);
 return (void*)original;
}
typedef struct {uint32_t *begin,*end,*capacity;} CastleFloorVector;
static CastleFloorVector (*floor_rewards_original)(void*);
static CastleFloorVector castle_floor_rewards(void *result){
 if(engine&&pending_floor&&pending_event==active_event){
  uint32_t *pair=malloc(8);
  if(pair){
   pair[0]=pending_floor;pair[1]=0;
#if defined(__arm__)
   *(uint32_t*)((char*)result+0x118)=pending_event;
#else
   *(uint32_t*)((char*)result+0x1b8)=pending_event;
#endif
   return (CastleFloorVector){pair,pair+2,pair+2};
  }
 }
 return floor_rewards_original(result);
}
static void (*release_original)(void*);
static void *node_parent(void *node){
 if(!node)return NULL;
 return ((void*(*)(void*))(*(uintptr_t**)node)[73])(node);
}
#include "castle/menu.h"
static void castle_release(void *widget){
 unsigned tag=((unsigned(*)(void*))(*(uintptr_t**)widget)[84])(widget);
 if(menu_release(widget,tag))return;
 if(tag!=0x43534421&&tag!=0x43535438){
  if(reset_all_intent||replay_event){
   void *node=widget;int inside=0;
   for(unsigned i=0;node&&i<32;i++,node=node_parent(node))if(node==reset_dialog){inside=1;break;}
   if(!inside){reset_all_intent=0;replay_event=replay_quest=0;reset_dialog=NULL;}
  }
  release_original(widget);return;
 }
 ensure_state();if(!engine||state_error||active_request)return;
#if defined(__arm__)
 const uintptr_t period_vtable=0x147b6cc;const unsigned event_offset=0x50;
#else
 const uintptr_t period_vtable=0x22850e0;const unsigned event_offset=0x88;
#endif
 void *period=widget;
 for(unsigned i=0;period&&i<32;i++,period=node_parent(period))if(*(uintptr_t*)period==gamebase+period_vtable)break;
 if(!period||*(uintptr_t*)period!=gamebase+period_vtable){if(tag==0x43535438)release_original(widget);return;}
 char*game=((void*(*)(void))(gamebase+A_GAME))();
 unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+event_offset);
 unsigned first=0;for(unsigned i=0;i<sizeof(castle_plans)/sizeof(castle_plans[0]);i++)if(castle_plans[i].event==event){first=castle_plans[i].first;break;}
 if(!first){if(tag==0x43535438)release_original(widget);return;}
 if(menu_closing||((void*(*)(void*,unsigned))(*(uintptr_t**)period)[66])(period,MENU_TAG))return;
 reset_all_intent=0;replay_event=replay_quest=0;reset_dialog=NULL;
 menu_sound(0);
 menu_open(period,event,tag==0x43535438?MENU_SETTINGS:MENU_DIFFICULTY,0,0,NULL);
}

static int install_castle_ui(uintptr_t base){
#if defined(__arm__)
 const unsigned char expected[]={0x2d,0xe9,0xf0,0x4b,0x84,0xb0,0x04,0x46};
 const uintptr_t entry=0x67dc7c;
#else
 const unsigned char expected[]={0xf6,0x57,0xbd,0xa9,0xf4,0x4f,0x01,0xa9,0xfd,0x7b,0x02,0xa9,0xfd,0x83,0x00,0x91};
 const uintptr_t entry=0xc673a4;
#endif
 floor_rewards_original=(CastleFloorVector(*)(void*))hook_function(base+entry,(void*)castle_floor_rewards,expected,sizeof(expected));
 if(!floor_rewards_original)return 0;
#if defined(__arm__)
 const unsigned char release_expected[]={0x10,0xb5,0x04,0x46,0xe8,0xf0,0x08,0xfa};
 const uintptr_t release_entry=0xd0dfd0;
#else
 const unsigned char release_expected[]={0xf4,0x4f,0xbe,0xa9,0xfd,0x7b,0x01,0xa9,0xfd,0x43,0x00,0x91,0xff,0x83,0x00,0xd1};
 const uintptr_t release_entry=0x16b02f0;
#endif
 release_original=(void(*)(void*))hook_function(base+release_entry,(void*)castle_release,release_expected,sizeof(release_expected));
 return release_original!=NULL;
}
#include "castle/progress_bridge.h"
#include "castle/ui_flow.h"
#include "rogue/roster.h"
#include "rogue/entrance.h"
static int install_bridge(uintptr_t base){
 uintptr_t *update=(uintptr_t*)(base+A_UPDATE_SLOT);
 if(*update!=base+A_UPDATE){LOG("Unknown QuestScene update");return 0;}
 // Relocated prologues contain only stack/register instructions, no PC operands.
#if defined(__arm__)
 const unsigned jump_size=8;
 const unsigned char expected[8]={0x2d,0xe9,0xf0,0x41,0x0d,0x46,0x04,0x46};
 const unsigned char status_expected[8]={0x10,0xb5,0x82,0xb0,0x0d,0x4a,0x00,0xf5};
#else
 const unsigned jump_size=16;
 const unsigned char expected[16]={0xf6,0x57,0xbd,0xa9,0xf4,0x4f,0x01,0xa9,0xfd,0x7b,0x02,0xa9,0xfd,0x83,0x00,0x91};
 const unsigned char status_expected[8]={0x08,0xb4,0x41,0xf9,0x08,0x01,0x00,0xb4};
#endif
 unsigned char *entry=(unsigned char*)(base+A_CONFIGURE);
 if(memcmp(entry,expected,sizeof(expected))){LOG("Unknown configure prologue");return 0;}
 unsigned char *status_entry=(unsigned char*)(base+A_EVENT_STATUS);
 if(memcmp(status_entry,status_expected,8)){LOG("Unknown event-status prologue");return 0;}
 unsigned char *trampoline=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 if(trampoline==MAP_FAILED)return 0;
 memcpy(trampoline,entry,jump_size);
 uintptr_t continuation=(uintptr_t)(entry+jump_size),original_code=(uintptr_t)trampoline;
#if defined(__arm__)
 continuation|=1;original_code|=1;
#endif
 absolute_jump(trampoline+jump_size,continuation);
 __builtin___clear_cache((char*)trampoline,(char*)trampoline+2*jump_size);
 if(mprotect(trampoline,4096,PROT_READ|PROT_EXEC)){munmap(trampoline,4096);return 0;}
 configure_original=(void(*)(void*,void*))original_code;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(uintptr_t)entry&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE|PROT_EXEC))return 0;
 absolute_jump(entry,(uintptr_t)configure_castle);
 __builtin___clear_cache((char*)entry,(char*)entry+jump_size);
 mprotect((void*)start,page,PROT_READ|PROT_EXEC);
 uintptr_t update_page=(uintptr_t)update&~((uintptr_t)page-1);
 if(mprotect((void*)update_page,page,PROT_READ|PROT_WRITE))return 0;
 update_original=(void(*)(void*,float))*update;*update=(uintptr_t)update_castle;
 mprotect((void*)update_page,page,PROT_READ);
 uintptr_t status_page=(uintptr_t)status_entry&~((uintptr_t)page-1);
 if(mprotect((void*)status_page,page,PROT_READ|PROT_WRITE|PROT_EXEC))return 0;
 absolute_jump(status_entry,(uintptr_t)castle_event_status);
 __builtin___clear_cache((char*)status_entry,(char*)status_entry+jump_size);
 mprotect((void*)status_page,page,PROT_READ|PROT_EXEC);
 if(!install_castle_ui(base))return 0;
 if(!install_castle_progress(base))return 0;
 if(!install_castle_flow(base))return 0;
 if(!install_battle_rules(base))return 0;
 if(!install_slay_roster(base))return 0;
 if(!install_slay_entrance(base))return 0;
 LOG("Installed Castle configuration, progression and original completion UI hooks");return 1;
}
