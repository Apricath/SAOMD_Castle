// Original ConfirmPopup presentation, local-only business logic. Both ABIs
// verified from the pristine client; see docs/architecture/r20-local-menu.md.
#if defined(__arm__)
#define MENU_FACTORY 0x5cce79
#define MENU_LOAD 0x88cbf1
#define MENU_CONTENT 0x6e2d8d
#define MENU_TITLE 0x6e2dd1
#define MENU_FIND 0x88c151
#define MENU_TEXT 0x8d11e5
#define MENU_RETAIN 0xdf63e9
#define MENU_RELEASE 0xdf63f1
#define MENU_BUSY_OFFSET 0x262
#define MENU_AUTORELEASE 0xdf640d
#define MENU_SOUND_MANAGER 0x7bcfd5
#define MENU_PLAY_SOUND 0x7bf841
#else
#define MENU_FACTORY 0xb55cac
#define MENU_LOAD 0xfb15a8
#define MENU_CONTENT 0xd06424
#define MENU_TITLE 0xd06480
#define MENU_FIND 0xfaffc4
#define MENU_TEXT 0x10138dc
#define MENU_RETAIN 0x1808e48
#define MENU_RELEASE 0x1808e58
#define MENU_BUSY_OFFSET 0x32a
#define MENU_AUTORELEASE 0x1808e7c
#define MENU_SOUND_MANAGER 0xe6a9ac
#define MENU_PLAY_SOUND 0xe6efdc
#endif
#define MENU_TAG 0x43534d00u
enum {MENU_SETTINGS=1,MENU_RESET,MENU_REPLAY,MENU_CHECKPOINTS,MENU_COMMAND,MENU_INFO,MENU_DIFFICULTY,
 MENU_RULE_TAGS,MENU_RULE_CHOICES,MENU_RULE_SUMMARY,MENU_RULE_SAVE,MENU_RULE_FILTER};
static unsigned menu_event,menu_key,menu_mode,menu_page;
static char menu_command[100];
static void menu_sound(int cancel){
 // Use the ordinary menu/button sound (17002), not ConfirmPopup's warning
 // confirmation/cancel effects (17003/17004). All local menu clicks match.
 (void)cancel;
 void *manager=((void*(*)(void))(gamebase+MENU_SOUND_MANAGER))();
 if(manager)((void(*)(void*,unsigned))(gamebase+MENU_PLAY_SOUND))(manager,17002);
}
static void flow_refresh_local(void *layer,unsigned event,unsigned first);
static void *menu_find(void *parent,const char *value){
 uintptr_t s[3]={((strlen(value)+16)&~(uintptr_t)15)|1,strlen(value),(uintptr_t)value};
 return ((void*(*)(void*,void*))(gamebase+MENU_FIND))(parent,s);
}
static void menu_text(void *node,const char *value){
 if(!node)return;
 uintptr_t s[3]={((strlen(value)+16)&~(uintptr_t)15)|1,strlen(value),(uintptr_t)value};
 ((void(*)(void*,void*))(gamebase+MENU_TEXT))(node,s);
}
static void menu_visible(void *node,int visible){if(node)((void(*)(void*,int))(*(uintptr_t**)node)[44])(node,visible);}
static void menu_tag(void *node,unsigned tag){if(node)((void(*)(void*,unsigned))(*(uintptr_t**)node)[85])(node,tag);}
static int menu_test(void){
 char path[256];snprintf(path,sizeof(path),"%s",state_path);char*s=strrchr(path,'/');if(!s)return 0;
 strcpy(s+1,"castle-test-mode");return access(path,F_OK)==0;
}
static void menu_hold_frame(void *node){
 ((void(*)(void*))(gamebase+MENU_RETAIN))(node);
 ((void*(*)(void*))(gamebase+MENU_AUTORELEASE))(node);
}
#include "castle/menu_callback.h"
static unsigned menu_quest(unsigned event,unsigned index){
 unsigned count=0;
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)
  if(castle_plans[castle_quests[i].plan].event==event&&count++==index)return castle_quests[i].key;
 return 0;
}
static void menu_labels(void *dialog,unsigned index,const char *text,int visible){
 char name[64];snprintf(name,sizeof(name),"castle_menu_button_%u",index);menu_visible(menu_find(dialog,name),visible);
 for(unsigned j=0;j<2;j++){snprintf(name,sizeof(name),"castle_menu_label_%u_%u",index,j);menu_text(menu_find(dialog,name),text);}
}
static void menu_open(void *period,unsigned event,unsigned mode,unsigned key,unsigned page,const char *message);
#include "castle/rules_menu.h"
static void menu_request_command(void*,unsigned,const char*);
#include "rogue/menu.h"
static void menu_open(void *period,unsigned event,unsigned mode,unsigned key,unsigned page,const char *message){
 if(!period||!engine||state_error||active_request||menu_closing)return;
 if(((void*(*)(void*,unsigned))(*(uintptr_t**)period)[66])(period,MENU_TAG))return;
 if(event==SLAY_EVENT&&!slay_ready())return;
 if(mode==MENU_DIFFICULTY&&!key){rule_draft=castle_rules(engine,event);if(event==SLAY_EVENT)slay_draft_inherit=slay.state.inherit;}
 int rule_list=mode==MENU_DIFFICULTY||mode==MENU_RULE_TAGS||mode==MENU_RULE_CHOICES;
 const char *path=(mode==MENU_SETTINGS||mode==MENU_CHECKPOINTS||mode==SLAY_MENU_INFO||mode==SLAY_MENU_ROSTER||rule_list)?"ui/quest/castle_local_settings.csb":"ui/quest/castle_local_confirm.csb";
 if(mode==SLAY_MENU_REWARDS)path="ui/rogue/rewards.csb";
 if(mode==MENU_RULE_FILTER){
  castle_filter_begin(&filter_draft,key,&rule_draft);
  path=filter_path(key);
 }
 uintptr_t s[3]={((strlen(path)+16)&~(uintptr_t)15)|1,strlen(path),(uintptr_t)path};
 void *content=((void*(*)(void*))(gamebase+MENU_LOAD))(s);if(!content){LOG("MENU missing content");return;}
 if(mode==SLAY_MENU_REWARDS)slay_reward_attach(content);
 void *dialog=((void*(*)(void))(gamebase+MENU_FACTORY))();if(!dialog)return;
 menu_event=event;menu_mode=mode;menu_key=key;menu_page=page;
 menu_tag(dialog,MENU_TAG);
 ((void(*)(void*,void*,int))(*(uintptr_t**)period)[63])(period,dialog,700);
 ((void(*)(void*,void*))(gamebase+MENU_CONTENT))(dialog,content);
 const char *title=mode==MENU_SETTINGS?(menu_test()?"Settings / TEST":"Settings"):mode==MENU_CHECKPOINTS?"Test Checkpoints":rule_list?(castle_can_change_rules(engine,event)?"Difficulty / Draft":"Difficulty / Locked"):"Attention";
 if(mode==MENU_RULE_FILTER)title=filter_name(key);
 if(mode==SLAY_MENU_REWARDS)title=slay.state.ended?"Castle conquered":"All three received";
 ((void(*)(void*,const char*))(gamebase+MENU_TITLE))(dialog,title);
 menu_tag(menu_find(dialog,"button_ok"),MENU_TAG+1);
 menu_tag(menu_find(dialog,"button_cancel"),MENU_TAG+2);
 int single=mode==SLAY_MENU_REWARDS||mode==SLAY_MENU_INFO||mode==SLAY_MENU_ROSTER||mode==MENU_SETTINGS||mode==MENU_CHECKPOINTS||mode==MENU_INFO||mode==MENU_RULE_SUMMARY||rule_list;
 if(mode==MENU_RULE_FILTER&&!castle_can_change_rules(engine,event))single=1;
 menu_visible(menu_find(dialog,"button_ok"),!single);
 if(single){
  void *cancel=menu_find(dialog,"button_cancel");
  // Node::setPositionX, also used by native ConfirmPopup's one-button mode.
  if(cancel)((void(*)(void*,float))(*(uintptr_t**)cancel)[25])(cancel,375.0f);
 }
 if(event==SLAY_EVENT&&(mode==MENU_SETTINGS||mode==SLAY_MENU_INFO||mode==SLAY_MENU_ROSTER)){slay_extra_labels(dialog,mode,page);}
 else if(event==SLAY_EVENT&&rule_list){slay_rule_labels(dialog,mode,key,page);}
 else if(mode==MENU_RULE_FILTER){filter_labels(dialog,event);}
 else if(rule_list){rule_menu_labels(dialog,event,mode,key,page);}
 else if(mode==MENU_SETTINGS){
  const char *labels[]={"Reset Castle","Test: choose checkpoint","Test: final checkpoint","Test: tower completed","Save test snapshot","Restore test snapshot",menu_test()?"Return to formal save":"Enter separate test save"};
  for(unsigned i=0;i<7;i++)menu_labels(dialog,i,labels[i],1);
 }else if(mode==MENU_CHECKPOINTS){
  for(unsigned i=0;i<5;i++){
   unsigned q=menu_quest(event,page*5+i);const CastleQuest *row=bridge_quest(event,q);char label[80]="";
   if(row)snprintf(label,sizeof(label),"Floor %u - %u",row->first_floor,row->last_floor);
   menu_labels(dialog,i,label,row!=NULL);
  }
  menu_labels(dialog,5,"Previous page",page>0);
  menu_labels(dialog,6,"Next page",menu_quest(event,(page+1)*5)!=0);
 }else{
  if(mode==MENU_RESET)message="Reset this entire Castle?\nProgress, trophies, card uses and deaths\nwill be cleared in the current save.\nOther Castles remain unchanged.";
  if(mode==MENU_REPLAY)message="Replay this completed section?\nStart from its first floor.\nRestore this section's card uses / deaths.\nKeep trophies and unlocked floors.";
  if(mode==MENU_RULE_SAVE)message="Save these Castle rules?\nThey lock when a valid expedition starts.\nOnly a full tower reset unlocks them.\nCancel keeps the current draft.";
  if(event==SLAY_EVENT&&mode==MENU_RESET)message="End this run and start a new one?\nA new seed and initial roster will be created.\nAll progress in this run will be lost.";
  menu_text(menu_find(dialog,"castle_menu_message"),message?message:"");
 }
 uintptr_t empty[6]={0};((void(*)(void*,int,void*))(*(uintptr_t**)dialog)[198])(dialog,1,empty);
 LOG("CASTLE native menu event=%u mode=%u key=%u page=%u",event,mode,key,page);
}
static void menu_request_command(void *period,unsigned event,const char *command){
 snprintf(menu_command,sizeof(menu_command),"%s",command);
 const char *message=!strcmp(command,"confirmed snapshot")?"Save the current test snapshot?\nThe game will stay open.\nYour formal save is unchanged.":"This test operation needs a restart\nto safely reload game caches.\nConfirm to save the request and exit.\nThen reopen the game manually.\nYour formal save is preserved.";
 menu_open(period,event,MENU_COMMAND,0,0,message);
}
static int menu_dispatch(MenuClose *context){
 void *period=context->period;
 unsigned event=context->event,mode=context->mode,key=context->key,page=context->page,tag=context->tag;
 if(event==SLAY_EVENT&&slay_menu_dispatch(period,mode,key,page,tag))return 1;
 if(event!=SLAY_EVENT&&mode>=MENU_DIFFICULTY&&rule_menu_dispatch(period,event,mode,key,page,tag))return 1;
 if(tag==MENU_TAG+2)return 1;
 if(!engine||state_error||active_request)return 1;
 if(tag==MENU_TAG+1){
  if(mode==MENU_RESET||mode==MENU_REPLAY){
   if(mode==MENU_REPLAY&&(!bridge_quest(event,key)||castle_current(engine,event,key)))return 1;
   int rc=mode==MENU_RESET?castle_reset_all(engine,event):castle_reset(engine,event,key);
   LOG("CASTLE native reset mode=%u event=%u key=%u result=%d",mode,event,key,rc);
   if(rc){menu_open(period,event,MENU_INFO,0,0,"Cannot save Castle progress.\nNo UI refresh was performed.\nPlease export the diagnostic logs.");return 1;}
   unsigned first=mode==MENU_RESET?castle_frontier(engine,event):castle_current(engine,event,key);
   pending_floor=pending_event=0;result_party_valid=0;
   flow_refresh_local(period,event,first);
  }else if(mode==MENU_COMMAND){
   // Confirmation is already in-game. Java receives values, never Node pointers.
   emit_castle_request(event,context->command,0);
  }
  return 1;
 }
 unsigned index=tag-(MENU_TAG+0x10);if(index>=7)return 1;
 if(mode==MENU_CHECKPOINTS){
  if(index==5||index==6){menu_open(period,event,MENU_CHECKPOINTS,0,index==5?(page?page-1:0):page+1,NULL);return 1;}
  unsigned q=menu_quest(event,page*5+index);if(q){char cmd[90];snprintf(cmd,sizeof(cmd),"confirmed preset %u %u 0",event,q);menu_request_command(period,event,cmd);}return 1;
 }
 if(mode!=MENU_SETTINGS)return 1;
 if(index==0)menu_open(period,event,MENU_RESET,0,0,NULL);
 else if(index==1)menu_open(period,event,MENU_CHECKPOINTS,0,0,NULL);
 else if(index==2||index==3){
  unsigned last=0;for(unsigned i=0,q;(q=menu_quest(event,i));i++)last=q;
  char cmd[90];snprintf(cmd,sizeof(cmd),"confirmed preset %u %u %u",event,last,index==3);menu_request_command(period,event,cmd);
 }else if(index==4||index==5){
  if(!menu_test())menu_open(period,event,MENU_INFO,0,0,"Enter the separate test save first.\nYour formal save will be preserved.");
  else menu_request_command(period,event,index==4?"confirmed snapshot":"confirmed restore");
 }else menu_request_command(period,event,menu_test()?"confirmed formal":"confirmed test");
 return 1;
}
static int menu_release(void *widget,unsigned tag){
 if((tag<MENU_TAG+1||tag>MENU_TAG+0x16)&&(tag<FILTER_TAG||tag>FILTER_TAG+0x42))return 0;
 void *dialog=widget;
 for(unsigned i=0;dialog&&i<32;i++,dialog=node_parent(dialog))
  if(((unsigned(*)(void*))(*(uintptr_t**)dialog)[84])(dialog)==MENU_TAG)break;
 if(!dialog||((unsigned(*)(void*))(*(uintptr_t**)dialog)[84])(dialog)!=MENU_TAG)return 1;
 if(menu_closing||*((unsigned char*)dialog+MENU_BUSY_OFFSET))return 1;
 if(menu_mode==MENU_RULE_FILTER){
  if(filter_click(dialog,menu_event,tag))return 1;
  if(tag==MENU_TAG+1&&!castle_filter_valid(&filter_draft)){filter_labels(dialog,menu_event);return 1;}
 }else if(tag>=FILTER_TAG)return 1;
 void *period=node_parent(dialog);if(!period)return 1;
 MenuClose *context=calloc(1,sizeof(*context));if(!context){LOG("MENU allocation failed");return 1;}
 context->refs=1;context->dialog=dialog;context->period=period;context->tag=tag;
 context->event=menu_event;context->mode=menu_mode;context->key=menu_key;context->page=menu_page;
 snprintf(context->command,sizeof(context->command),"%s",menu_command);
 ((void(*)(void*))(gamebase+MENU_RETAIN))(period);
 MenuFunction fun={menu_function_vtable,context};
 uintptr_t callback[6] __attribute__((aligned(16)))={0};callback[4]=(uintptr_t)&fun;
 menu_closing=dialog;menu_sound(tag==MENU_TAG+2);menu_hold_frame(widget);
 // Native hide restores scene listeners, invokes our callback, then hides and
 // removes itself. Never remove a Node while its close action is executing.
 ((void(*)(void*,int,void*,int))(*(uintptr_t**)dialog)[199])(dialog,1,callback,1);
 menu_function_destroy(&fun);
 return 1;
}
