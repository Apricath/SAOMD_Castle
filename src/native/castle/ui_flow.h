// Castle-only UI repairs. See interfaces.md for evidence and callback ordering.
static void (*show_reset_original)(void*,void*);
static void (*reset_done_original)(void*,void*);
static void (*floor_popup_original)(void*);
static void (*list_back_original)(void*);
static void (*continue_original)(void*,int);
static void (*slay_treasure_original)(void*,unsigned);
#if defined(__arm__)
#define FLOW_GAME_EVENT 0x50
#define FLOW_CONTINUE 0x6d29c5
#define FLOW_STARTED 0x30c
#define FLOW_GAME_RESUMING 0x1e3
#define FLOW_EVENT_SUCCESS 0x75d199
#define FLOW_LIST_BACK 0x750b51
#define FLOW_REWARD_RESULT 0x560
#define FLOW_REWARD_STEP 0x564
#define FLOW_RESULT_QUEST 0x48
#define FLOW_NEXT_REWARD 0xb14b7d
#define FLOW_SCROLL_LIST 0x28c
#define FLOW_BACK_EVENT 0x5a02dd
#else
#define FLOW_GAME_EVENT 0x88
#define FLOW_CONTINUE 0xceeba8
#define FLOW_STARTED 0x468
#define FLOW_GAME_RESUMING 0x2d7
#define FLOW_EVENT_SUCCESS 0xdd1870
#define FLOW_LIST_BACK 0xdbcb50
#define FLOW_REWARD_RESULT 0x7d8
#define FLOW_REWARD_STEP 0x7e0
#define FLOW_RESULT_QUEST 0x68
#define FLOW_NEXT_REWARD 0x1385b80
#define FLOW_SCROLL_LIST 0x368
#define FLOW_BACK_EVENT 0xb0f9a8
#endif
static unsigned local_refresh_event;
static void flow_list_visible(void *layer,int visible){
 void *list=*(void**)((char*)layer+FLOW_SCROLL_LIST);
 if(list)((void(*)(void*,int))(*(uintptr_t**)list)[44])(list,visible);
}
static void castle_list_back(void *layer){
 // The checkpoint close callback uses this native list-return path. Restore
 // the container before its original entrance animation; no retained pointers.
 if(local_refresh_event){
  char *game=((void*(*)(void))(gamebase+A_GAME))();
  unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+FLOW_GAME_EVENT);
  if(event==local_refresh_event){
   local_refresh_event=0;
   ((void(*)(void*))(*(uintptr_t**)layer)[203])(layer);
   LOG("CASTLE local refresh after checkpoint close event=%u",event);
  }
 }
 flow_list_visible(layer,1);
 list_back_original(layer);
}
static void *flow_child(void *layer,unsigned tag){
 return ((void*(*)(void*,unsigned))(*(uintptr_t**)layer)[66])(layer,tag);
}
static void flow_refresh_local(void *layer,unsigned event,unsigned first){
 char *game=((void*(*)(void))(gamebase+A_GAME))();
 game[FLOW_GAME_RESUMING]=0;*((unsigned char*)layer+FLOW_STARTED)=0;
 sync_progress(gamebase);sync_characters(gamebase);
 if(first){
  void *quest=((void*(*)(void*,unsigned,unsigned))(gamebase+A_GET_QUEST))(api_instance(gamebase),first,0);
  if(quest)configure_castle(game,quest);
 }
 local_refresh_event=event;
 if(flow_child(layer,100)){
  // Same BackButtonEvent branch as original resetDone: checkpoint owns its
  // teardown. Its list-return callback performs the rebuild after closing.
  ((void(*)(const char*))(gamebase+FLOW_BACK_EVENT))("BackButtonEvent::eventName");
 }else castle_list_back(layer);
}
static void castle_continue(void *layer,int fresh){
 ensure_state();
 if(engine&&!state_error&&!active_request){
  char *game=((void*(*)(void))(gamebase+A_GAME))();
  unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+FLOW_GAME_EVENT);
  unsigned key=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_QUEST);
  const CastleQuest *q=bridge_quest(event,key);
  if(q&&!castle_current(engine,event,key)){
   // Intercept before native checkpoint construction. A finished section has
   // no startable quest; viewing it must not implicitly rewind the save.
   game[FLOW_GAME_RESUMING]=0;
   *((unsigned char*)layer+FLOW_STARTED)=0;
   // The ScrollView sits under a hidden list root (tag 1). Native listBack
   // reveals that root using its entrance action. Showing only the ScrollView
   // leaves an empty screen after the final result despite a correct save.
   castle_list_back(layer);
   LOG("CASTLE completed automatic return event=%u quest=%u; no replay prompt",event,key);
   return;
  }
 }
 continue_original(layer,fresh);
}
static void castle_show_reset(void *layer,void *event_data){
 ensure_state();
 if(engine&&!state_error&&!reset_all_intent&&!flow_child(layer,100)){
  char *game=((void*(*)(void))(gamebase+A_GAME))();
  unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+FLOW_GAME_EVENT);
  unsigned selected=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_QUEST);
  if(bridge_quest(event,selected)&&!castle_current(engine,event,selected)){
   if(event==SLAY_EVENT){menu_open(layer,event,SLAY_MENU_INFO,0,0,NULL);return;}
   // showReset is the explicit list-click path, unlike showDungeonContinue
   // which is also reached automatically after the last floor result.
   menu_open(layer,event,MENU_REPLAY,selected,0,NULL);return;
  }
  unsigned next=castle_resume_entry(engine,event,selected);
  if(next){
   void *quest=((void*(*)(void*,unsigned,unsigned))(gamebase+A_GET_QUEST))(api_instance(gamebase),next,0);
   if(quest){
    configure_castle(game,quest);
    LOG("CASTLE ENTRY resume event=%u selected=%u checkpoint=%u",event,selected,next);
    // The ordinary banner-resume branch uses showDungeonContinue(false).
    // A list click additionally has a live ScrollView behind the checkpoint.
    // Hide that container, not the common banner or the checkpoint children.
    flow_list_visible(layer,0);
    ((void(*)(void*,int))(gamebase+FLOW_CONTINUE))(layer,0);
    *((unsigned char*)layer+FLOW_STARTED)=1;return;
   }
  }
 }
 // Explicit Reset Castle, another section, or checkpoint's Return to Entrance
 // button retain the original confirmation. Only same-section list entry skips.
 show_reset_original(layer,event_data);
}
static void castle_reset_done(void *layer,void *event_data){
 if(reset_full_refresh&&engine&&!state_error&&event_data&&
    ((int(*)(void*))(*(uintptr_t**)layer)[45])(layer)&&
    ((int(*)(void*))(gamebase+FLOW_EVENT_SUCCESS))(event_data)){
  char *game=((void*(*)(void))(gamebase+A_GAME))();
  unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+FLOW_GAME_EVENT);
  if(event==reset_full_refresh){
   reset_full_refresh=0;
   unsigned first=reset_refresh_quest?reset_refresh_quest:castle_frontier(engine,event);reset_refresh_quest=0;
   LOG("CASTLE RESET refresh list event=%u first=%u",event,first);
   // Same safe rebuild/back path as the native reset handler's alternate
   // branch. Never dereference its selected-button field (+430/+2f0): a
   // standalone Reset Castle click has no selected quest button.
   flow_refresh_local(layer,event,first);return;
  }
 }
 reset_done_original(layer,event_data);
}
static void slay_result_continue(void*widget){
 // IncentiveUI::onPushNext emits this event after hiding its contents.
 // Rewards have already committed; this callback performs no grant/request.
 menu_visible(flow_child(widget,1),0);
 ((void(*)(const char*))(gamebase+FLOW_BACK_EVENT))("PushNextEvent::eventName");
}
static void slay_treasure_show(void*widget,unsigned state){
 if(state!=1||active_event!=SLAY_EVENT||!slay_ready()||!slay_last_result.valid||
    slay_last_result.quest!=slay.state.last_quest||!slay.state.last_outcome){slay_treasure_original(widget,state);return;}
 menu_visible(flow_child(widget,1),0);
 char summary[500];
 if(slay.state.ended)slay_summary(summary,sizeof(summary));
 else snprintf(summary,sizeof(summary),"All three characters are now available.\nNo selection is required. Each has %u use(s).\nNext checkpoint: Floor %u",slay_use_limit(&slay.state),slay.state.checkpoint*2+1);
 menu_open(widget,SLAY_EVENT,SLAY_MENU_REWARDS,0,0,summary);
 LOG("SLAY reward display quest=%u ids=%u,%u,%u",slay.state.last_quest,slay.state.last_rewards[0],slay.state.last_rewards[1],slay.state.last_rewards[2]);
}
static void castle_floor_popup(void *widget){
 unsigned char *result=*(unsigned char**)((unsigned char*)widget+FLOW_REWARD_RESULT);
 if(result){
  unsigned key=*(unsigned*)(result+FLOW_RESULT_QUEST);int known=0;
  for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)if(castle_quests[i].key==key){known=1;break;}
  unsigned step=*(unsigned*)((unsigned char*)widget+FLOW_REWARD_STEP);
  if(known&&step>=1&&step<=14){
   LOG("CASTLE skip unsupported Floor Reward / Unlock Ability quest=%u step=%u",key,step);
   // Use the original empty-reward continuation, not a bare return: otherwise
   // the result layer would remain waiting forever for a popup completion.
   ((void(*)(void*,unsigned))(gamebase+FLOW_NEXT_REWARD))(widget,step+1);return;
  }
 }
 floor_popup_original(widget);
}
static int install_castle_flow(uintptr_t base){
#if defined(__arm__)
 const uintptr_t cont=0x6d29c4;
 const unsigned char cont_code[]={0x2d,0xe9,0xf0,0x4b,0x8e,0xb0,0x04,0x46};
 const uintptr_t show=0x6d18e4,done=0x6d11bc,reward=0xb15b10,back=0x750b50;
 const unsigned char back_code[]={0x2d,0xe9,0xf0,0x47,0x88,0xb0,0xdf,0xf8,0xb0,0xa0,0x04,0x46};
 const unsigned char show_code[]={0x2d,0xe9,0xf0,0x4f,0xc3,0xb0,0xdf,0xf8,0xb0,0x45,0x07,0x46};
 const unsigned char done_code[]={0x2d,0xe9,0x30,0x48,0x04,0x46,0x0d,0x46};
 const unsigned char reward_code[]={0x2d,0xe9,0xf0,0x4f,0xb7,0xb0,0x82,0x46};
 const uintptr_t treasure=0xb09720;
 const unsigned char treasure_code[]={0x2d,0xe9,0xf0,0x41,0xa0,0xb0,0x04,0x46};
#else
 const uintptr_t cont=0xceeba8;
 const unsigned char cont_code[]={0xf8,0x5f,0xbc,0xa9,0xf6,0x57,0x01,0xa9,0xf4,0x4f,0x02,0xa9,0xfd,0x7b,0x03,0xa9};
 const uintptr_t show=0xcecfcc,done=0xcec5e0,reward=0x13872e0,back=0xdbcb50;
 const unsigned char back_code[]={0xf8,0x5f,0xbc,0xa9,0xf6,0x57,0x01,0xa9,0xf4,0x4f,0x02,0xa9,0xfd,0x7b,0x03,0xa9};
 const unsigned char show_code[]={0xfc,0x6f,0xba,0xa9,0xfa,0x67,0x01,0xa9,0xf8,0x5f,0x02,0xa9,0xf6,0x57,0x03,0xa9};
 const unsigned char done_code[]={0xf4,0x4f,0xbe,0xa9,0xfd,0x7b,0x01,0xa9,0xfd,0x43,0x00,0x91,0xf3,0x03,0x00,0xaa};
 const unsigned char reward_code[]={0xfc,0x6f,0xba,0xa9,0xfa,0x67,0x01,0xa9,0xf8,0x5f,0x02,0xa9,0xf6,0x57,0x03,0xa9};
 const uintptr_t treasure=0x1374da4;
 const unsigned char treasure_code[]={0xfc,0x6f,0xbb,0xa9,0xf8,0x5f,0x01,0xa9,0xf6,0x57,0x02,0xa9,0xf4,0x4f,0x03,0xa9};
#endif
 show_reset_original=(void(*)(void*,void*))hook_function(base+show,(void*)castle_show_reset,show_code,sizeof(show_code));
 reset_done_original=(void(*)(void*,void*))hook_function(base+done,(void*)castle_reset_done,done_code,sizeof(done_code));
 floor_popup_original=(void(*)(void*))hook_function(base+reward,(void*)castle_floor_popup,reward_code,sizeof(reward_code));
 list_back_original=(void(*)(void*))hook_function(base+back,(void*)castle_list_back,back_code,sizeof(back_code));
 continue_original=(void(*)(void*,int))hook_function(base+cont,(void*)castle_continue,cont_code,sizeof(cont_code));
 slay_treasure_original=(void(*)(void*,unsigned))hook_function(base+treasure,(void*)slay_treasure_show,treasure_code,sizeof(treasure_code));
 return show_reset_original&&reset_done_original&&floor_popup_original&&list_back_original&&continue_original&&slay_treasure_original;
}
