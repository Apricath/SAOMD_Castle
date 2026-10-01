// Host-only dependency injection: generated header preserves UI flow logic,
// replacing absolute native-call addresses with the resolver below.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "castle/state.h"
#include "rogue/rogue.h"
static Slay slay;
static CastleResult slay_last_result;
static unsigned active_event,treasure_calls,next_events;
static void menu_visible(void*n,int visible){(void)n;assert(!visible);}
static int slay_ready(void){return 1;}
static void slay_summary(char*p,size_t n){snprintf(p,n,"Summary");}
int slay_key(unsigned q){return q>=SLAY_FIRST&&q<SLAY_FIRST+15;}
#define SLAY_MENU_REWARDS 43
#define SLAY_MENU_INFO 40
static unsigned slay_popups;
#include <contract.h>
#define A_GAME 1
#define A_UINT_GET 2
#define A_GET_QUEST 3
#define O_GAME_QUEST 0x1a0
#define LOG(...) ((void)0)
static CastleEngine *engine;
static int state_error,reset_all_intent;
static uint32_t reset_full_refresh;
static uint32_t active_request,replay_event,replay_quest,reset_refresh_quest;
static const CastleQuest *bridge_quest(unsigned event,unsigned key){
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)
  if(castle_quests[i].key==key&&castle_plans[castle_quests[i].plan].event==event)return &castle_quests[i];
 return NULL;
}
#define MENU_REPLAY 3
static void menu_open(void *layer,unsigned event,unsigned mode,unsigned key,unsigned page,const char *message){
 (void)layer;(void)page;(void)message;
 if(mode==SLAY_MENU_REWARDS){assert(event==SLAY_EVENT);slay_popups++;return;}
 assert(mode==MENU_REPLAY);replay_event=event;replay_quest=key;
}
static uintptr_t gamebase;
static uintptr_t resolve(unsigned);
static void ensure_state(void){}
static void sync_progress(uintptr_t b){(void)b;}
static void sync_characters(uintptr_t b){(void)b;}
static void *api_instance(uintptr_t b){(void)b;return NULL;}
static unsigned char game[0x400],layer[0x500],widget[0x900],result[0x330];
static unsigned descriptor,show_calls,old_show_calls,old_done_calls,popup_calls,back_calls,list_calls,next_step;
static int child,visible=1;
static uintptr_t list_node[1];
static int list_visible=1;
static int list_root_visible=1;
static void configure_castle(void*g,void*q){memcpy((char*)g+O_GAME_QUEST,q,4);}
static void *hook_function(uintptr_t a,void*b,const unsigned char*c,unsigned d){(void)a;(void)b;(void)c;(void)d;return NULL;}
#include <ui_flow_testcopy.h>
static void *get_game(void){return game;}
static unsigned get_unsigned(void*p){return *(unsigned*)p;}
static void *get_quest(void*api,unsigned key,unsigned diff){(void)api;(void)diff;descriptor=key;return &descriptor;}
static void continue_ui(void*l,int fresh){assert(l==layer&&fresh==0&&!list_visible);show_calls++;}
static int success(void*e){return *(int*)e;}
static void back(void*l){assert(l==layer&&list_visible);list_root_visible=1;back_calls++;}
static void set_list_visible(void*l,int shown){assert(l==list_node);list_visible=shown;}
static void next_reward(void*w,unsigned step){assert(w==widget);next_step=step;}
static void dispatch_back(const char *name){
 if(!strcmp(name,"PushNextEvent::eventName")){next_events++;return;}
 assert(!strcmp(name,"BackButtonEvent::eventName")&&child);
 // Native checkpoint removal precedes list refresh; the old layer must not
 // survive into the refreshed view.
 child=0;castle_list_back(layer);
}
static uintptr_t resolve(unsigned address){
 switch(address){
 case A_GAME:return (uintptr_t)get_game;
 case A_UINT_GET:return (uintptr_t)get_unsigned;
 case A_GET_QUEST:return (uintptr_t)get_quest;
 case FLOW_CONTINUE:return (uintptr_t)continue_ui;
 case FLOW_EVENT_SUCCESS:return (uintptr_t)success;
 case FLOW_LIST_BACK:return (uintptr_t)castle_list_back;
 case FLOW_NEXT_REWARD:return (uintptr_t)next_reward;
 case FLOW_BACK_EVENT:return (uintptr_t)dispatch_back;
 default:assert(0);return 0;
 }
}
static void *get_child(void*l,unsigned tag){if(l==widget&&tag==1)return list_node;assert(l==layer&&tag==100);return child?widget:NULL;}
static void old_treasure(void*w,unsigned state){assert(w==widget&&state);treasure_calls++;}
static int is_visible(void*l){assert(l==layer);return visible;}
static void rebuild(void*l){assert(l==layer&&!child);list_calls++;}
static void old_show(void*l,void*e){(void)l;(void)e;old_show_calls++;}
static void old_done(void*l,void*e){(void)l;(void)e;old_done_calls++;}
static void old_popup(void*w){(void)w;popup_calls++;}
static int sink(const void*p,size_t n,void*c){(void)p;(void)n;(void)c;return 0;}
int main(void){
 uintptr_t vt[204]={0};vt[45]=(uintptr_t)is_visible;vt[66]=(uintptr_t)get_child;vt[203]=(uintptr_t)rebuild;
 uintptr_t list_vt[46]={0};list_vt[44]=(uintptr_t)set_list_visible;list_node[0]=(uintptr_t)list_vt;
 *(void**)(layer+FLOW_SCROLL_LIST)=list_node;
 *(uintptr_t**)layer=vt;engine=castle_create(NULL,0,sink,NULL);assert(engine);
 *(uintptr_t**)widget=vt;slay_treasure_original=old_treasure;
 show_reset_original=old_show;reset_done_original=old_done;floor_popup_original=old_popup;
 list_back_original=back;
 continue_original=continue_ui;
 *(unsigned*)(game+FLOW_GAME_EVENT)=485601;*(unsigned*)(game+O_GAME_QUEST)=4856009;
 CastleCard card={12345,1};assert(!castle_begin(engine,485601,4856001,&card,1,1));assert(!castle_finish_scored(engine,1,1,20,0));
 castle_show_reset(layer,NULL);assert(show_calls==1&&!old_show_calls);assert(*(unsigned*)(game+O_GAME_QUEST)==4856002);assert(layer[FLOW_STARTED]==1);
 assert(!list_visible);castle_list_back(layer);assert(list_visible&&back_calls==1);back_calls=0;
 *(unsigned*)(game+O_GAME_QUEST)=4856009;
 castle_show_reset(layer,NULL);assert(show_calls==2&&!list_visible);
 castle_list_back(layer);assert(list_visible);back_calls=0;
 child=1;castle_show_reset(layer,NULL);assert(old_show_calls==1);child=0;
 reset_all_intent=1;castle_show_reset(layer,NULL);assert(old_show_calls==2);reset_all_intent=0;
 *(unsigned*)(game+O_GAME_QUEST)=4856018;castle_show_reset(layer,NULL);assert(old_show_calls==3);
 assert(!castle_reset_all(engine,485601));reset_full_refresh=485601;int ok=1;
 // No selected-button object exists: the host callback must never need one.
 assert(!*(void**)(layer+0x430));castle_reset_done(layer,&ok);
 assert(!reset_full_refresh&&list_calls==1&&back_calls==1&&!old_done_calls);
 assert(*(unsigned*)(game+O_GAME_QUEST)==4856001);
 // Reset from a checkpoint must close it before rebuilding.
 child=1;flow_refresh_local(layer,485601,4856001);
 assert(!child&&!local_refresh_event&&list_calls==2&&back_calls==2);
 list_calls=1;back_calls=1;
 reset_full_refresh=485601;ok=0;castle_reset_done(layer,&ok);assert(old_done_calls==1&&list_calls==1);
 ok=1;visible=0;castle_reset_done(layer,&ok);assert(old_done_calls==2&&list_calls==1);visible=1;reset_full_refresh=0;
 castle_reset_done(layer,&ok);assert(old_done_calls==3);
 *(unsigned char**)(widget+FLOW_REWARD_RESULT)=result;*(unsigned*)(result+FLOW_RESULT_QUEST)=4856009;
 *(unsigned*)(widget+FLOW_REWARD_STEP)=7;
 castle_floor_popup(widget);assert(next_step==8&&!popup_calls);
 *(unsigned*)(result+FLOW_RESULT_QUEST)=SLAY_FIRST;*(unsigned*)(widget+FLOW_REWARD_STEP)=1;
 slay.state.last_quest=SLAY_FIRST;slay.state.last_outcome=1;slay.state.checkpoint=1;
 slay_last_result=(CastleResult){SLAY_FIRST,1,7,1,45};
 slay_treasure_show(widget,1);assert(treasure_calls==1&&!slay_popups);
 active_event=SLAY_EVENT;SlayState before_rewards=slay.state;
 slay_treasure_show(widget,1);assert(slay_popups==1&&treasure_calls==1);
 slay_result_continue(widget);assert(next_events==1&&!memcmp(&before_rewards,&slay.state,sizeof(before_rewards)));
 slay_treasure_show(widget,2);assert(treasure_calls==2);
 slay_last_result.valid=0;slay_treasure_show(widget,1);assert(treasure_calls==3);
 *(unsigned*)(result+FLOW_RESULT_QUEST)=1001001;castle_floor_popup(widget);assert(popup_calls==1);
 *(unsigned char**)(widget+FLOW_REWARD_RESULT)=NULL;castle_floor_popup(widget);assert(popup_calls==2);
 // Complete all five sections, then inspect the final section without reset.
 assert(!castle_reset_all(engine,485601));unsigned req=100;
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++){
  const CastleQuest *q=&castle_quests[i];if(castle_plans[q->plan].event!=485601)continue;
  CastleCard c={req+20000,1};assert(!castle_begin(engine,485601,q->key,&c,1,req));
  assert(!castle_finish_scored(engine,req++,CASTLE_CLEAR,20,0));
 }
 *(unsigned*)(game+O_GAME_QUEST)=4856044;
 unsigned old_before=old_show_calls;unsigned before=show_calls;
 list_root_visible=0;unsigned back_before=back_calls;castle_continue(layer,0);
 assert(show_calls==before&&!replay_event&&!replay_quest);
 assert(list_root_visible&&back_calls==back_before+1);
 assert(old_show_calls==old_before);
 assert(castle_current(engine,485601,4856044)==0&&castle_cleared_floor(engine,485601)==100);
 // Cancel has no state mutation; accepting resets only the selected section.
 replay_event=replay_quest=0;castle_show_reset(layer,NULL);
 assert(replay_event==485601&&replay_quest==4856044);
 assert(!castle_reset(engine,485601,replay_quest));
 assert(castle_score(engine,4856044).trophies==7&&castle_cleared_floor(engine,485601)==100);
 reset_full_refresh=485601;reset_refresh_quest=4856037;castle_reset_done(layer,&ok);
 assert(*(unsigned*)(game+O_GAME_QUEST)==4856037&&!reset_refresh_quest);
 assert(castle_current(engine,485601,4856009)==0);
 castle_destroy(engine);puts("PASS: same-section resume, explicit reset, missing-button reset, failure pass-through, reward continuation");
}
