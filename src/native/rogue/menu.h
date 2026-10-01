// Separate rule meanings: only the selected ascension applies in this mode.
enum {SLAY_MENU_INFO=40,SLAY_MENU_SUMMARY,SLAY_MENU_ROSTER,SLAY_MENU_REWARDS};
static void slay_result_continue(void*);
static void *slay_load_ui(const char*path){
 uintptr_t s[3]={((strlen(path)+16)&~(uintptr_t)15)|1,strlen(path),(uintptr_t)path};
 return ((void*(*)(void*))(gamebase+MENU_LOAD))(s);
}
static void slay_reward_attach(void*content){
 for(unsigned i=0;i<3;i++)if(slay.state.last_rewards[i]){
  char path[80];snprintf(path,sizeof(path),"ui/rogue/%u.csb",slay.state.last_rewards[i]);void*card=slay_load_ui(path);
  if(!card)continue;
  ((void(*)(void*,float))(*(uintptr_t**)card)[25])(card,148.5f+227.35f*i);
  ((void(*)(void*,float))(*(uintptr_t**)card)[27])(card,25.0f);
  ((void(*)(void*,void*,int))(*(uintptr_t**)content)[63])(content,card,1);
 }
}
static unsigned slay_draft_inherit;
static const char*const slay_elements[]={"","Non","Fire","Water","Wind","Holy","Dark","Earth"};
static void slay_summary(char*out,size_t size){
 unsigned owned=0,dead=0,usable=0;
 for(unsigned i=0;i<slay.count;i++){SlayStatus*c=slay.state.cards+i;owned+=c->owned;dead+=c->dead;usable+=slay_card_available(c,slay_use_limit(&slay.state));}
 snprintf(out,size,"Slay the Castle / %u of 30 floors\nTime: %.1f s   Damage: %.0f\nHP recovered: %.0f   Deaths: %u\nCharacters: %u owned / %u available\nSeed: %u   Run: %u",slay.state.checkpoint*2,slay.state.seconds,slay.state.damage,slay.state.healing,dead,owned,usable,slay.state.seed,slay.state.run);
}
static void slay_rule_labels(void*dialog,unsigned mode,unsigned key,unsigned page){
 char text[140];unsigned count=mode==MENU_DIFFICULTY?4:mode==MENU_RULE_TAGS?5:8;
 for(unsigned i=0;i<5;i++){
  unsigned item=page*5+i;text[0]=0;
  if(item<count){
   if(mode==MENU_DIFFICULTY){
    const char*labels[]={"Select one ascension","Optional Tags","Review selected effect","Save rules"};
    snprintf(text,sizeof(text),"%s",labels[item]);
   }else if(mode==MENU_RULE_TAGS){
    const char*labels[]={"At most 2 characters","At most 1 character","Each character: once per run","Forbid all HP healing","Carry HP / MP between entries"};
    unsigned on=item==0?rule_draft.max_party==2:item==1?rule_draft.max_party==1:item==2?rule_draft.card_use!=0:item==3?rule_draft.forbid_healing:slay_draft_inherit;
    snprintf(text,sizeof(text),"[%c] %s",on?'x':' ',labels[item]);
   }else snprintf(text,sizeof(text),"[%c] Ascension %u%s",rule_draft.ascension==item?'x':' ',item,item?"":" / Normal");
  }
  menu_labels(dialog,i,text,item<count);
 }
 menu_labels(dialog,5,"Previous page",page>0);menu_labels(dialog,6,"Next page",(page+1)*5<count);(void)key;
}
static int slay_menu_dispatch(void*period,unsigned mode,unsigned key,unsigned page,unsigned tag){
 if(!slay_ready())return 1;
 if(mode==SLAY_MENU_REWARDS){if(tag==MENU_TAG+1||tag==MENU_TAG+2)slay_result_continue(period);return 1;}
 if(tag==MENU_TAG+2){
  if(mode==MENU_RULE_TAGS||mode==MENU_RULE_CHOICES||mode==MENU_RULE_SUMMARY)menu_open(period,SLAY_EVENT,MENU_DIFFICULTY,1,0,NULL);
  return 1;
 }
 if(mode==MENU_RULE_SAVE&&tag==MENU_TAG+1){
  int rc=slay_rules(&slay,rule_draft.ascension,rule_draft.max_party,rule_draft.forbid_healing,slay_draft_inherit,rule_draft.card_use!=0);
  menu_open(period,SLAY_EVENT,MENU_INFO,0,0,rc?"Rules are locked or could not be saved.":"Rules saved. Only the selected ascension applies.\nRules lock when the first expedition starts.");return 1;
 }
 unsigned i=tag-(MENU_TAG+0x10);if(i>=7)return 0;
 if(mode==MENU_SETTINGS){
  if(i==0){if(menu_test())menu_request_command(period,SLAY_EVENT,"confirmed formal");else menu_open(period,SLAY_EVENT,MENU_RESET,0,0,NULL);}
  else if(i==1){char msg[500];slay_summary(msg,sizeof(msg));menu_open(period,SLAY_EVENT,MENU_INFO,0,0,msg);}
  else if(i==2)menu_request_command(period,SLAY_EVENT,menu_test()?"confirmed formal":"confirmed slaytest");
  return 1;
 }
 if(mode==SLAY_MENU_INFO||mode==SLAY_MENU_ROSTER){
  if(i>=5)menu_open(period,SLAY_EVENT,mode,key,i==5?(page?page-1:0):page+1,NULL);
  else if(mode==SLAY_MENU_INFO){
   unsigned item=page*5+i,floor=item<2?slay.state.checkpoint*2+item+1:(item-1)*10;
   if(floor<1||floor>SLAY_FLOORS)return 1;
   SlayFloor*f=slay.state.floors+floor-1;const SlayEncounter*encounter=slay_encounter_for(&slay.state,floor-1);
   if(!encounter)return 1;
   char msg[420];CastleFactors factor=slay_factors(slay.state.ascension);
   snprintf(msg,sizeof(msg),"Floor %u / %s\n%s / %s\nLevel %u / HP multiplier %u%%\nATK multiplier %u%%\nPreview only. Entry remains at your checkpoint.",floor,floor%2?"3 enemies":"Boss",encounter->name,slay_elements[f->element],80+20*((floor-1)/10),((floor%2)?factor.enemy_hp:factor.boss_hp)/100,factor.enemy_atk/100);
   menu_open(period,SLAY_EVENT,MENU_INFO,0,0,msg);
  }
  return 1;
 }
 if(mode<MENU_DIFFICULTY||mode>MENU_RULE_SAVE)return 0;
 if(i>=5){menu_open(period,SLAY_EVENT,mode,key,i==5?(page?page-1:0):page+1,NULL);return 1;}
 unsigned item=page*5+i;
 if(mode==MENU_RULE_TAGS){
  if(!slay.state.started){if(item<2){unsigned cap=item?1:2;rule_draft.max_party=rule_draft.max_party==cap?0:cap;}else if(item==2)rule_draft.card_use=rule_draft.card_use?0:CASTLE_USE_TOWER;else if(item==3)rule_draft.forbid_healing^=1;else if(item==4)slay_draft_inherit^=1;}
  menu_open(period,SLAY_EVENT,mode,key,page,NULL);
 }else if(mode==MENU_RULE_CHOICES){if(!slay.state.started&&item<8)rule_draft.ascension=item;menu_open(period,SLAY_EVENT,mode,key,page,NULL);
 }else if(mode==MENU_DIFFICULTY){
  if(item<2)menu_open(period,SLAY_EVENT,item?MENU_RULE_TAGS:MENU_RULE_CHOICES,0,0,NULL);
  else if(item==2){
   CastleFactors f=slay_factors(rule_draft.ascension);char msg[360];
   snprintf(msg,sizeof(msg),"Ascension %u / one selected effect\nEnemy HP %u%% / Boss HP %u%%\nEnemy ATK %u%%\nEntry HP %u%% / MP %u%%%s\nEach character: %u use(s) for the entire run.",rule_draft.ascension,f.enemy_hp/100,f.boss_hp/100,f.enemy_atk/100,f.initial_hp/100,f.initial_mp/100,f.mp_cap?" (cap 120)":"",rule_draft.card_use?1u:2u);menu_open(period,SLAY_EVENT,MENU_RULE_SUMMARY,0,0,msg);
  }else if(item==3)menu_open(period,SLAY_EVENT,MENU_RULE_SAVE,0,0,NULL);
 }return 1;
}
static void slay_extra_labels(void*dialog,unsigned mode,unsigned page){
 if(mode==MENU_SETTINGS){
  const char*labels[]={"End run / start a new run","Run statistics",menu_test()?"Return to formal save":"Test this checkpoint (separate save)"};
  for(unsigned i=0;i<7;i++)menu_labels(dialog,i,i==0&&menu_test()?"End test / return to formal save":i<3?labels[i]:"",i<3);
  return;
 }
 unsigned count=0,indices[SLAY_CARDS];
 if(mode==SLAY_MENU_INFO)count=5;
 else for(unsigned i=0;i<slay.count;i++)if(slay.state.cards[i].owned)indices[count++]=i;
 for(unsigned i=0;i<5;i++){
  unsigned item=page*5+i;char text[200]="";
  if(item<count){
   if(mode==SLAY_MENU_INFO){unsigned floor=item<2?slay.state.checkpoint*2+item+1:(item-1)*10;snprintf(text,sizeof(text),"Floor %u / %s",floor,item<2?"Current pair":"Milestone preview");}
   else {unsigned k=indices[item];SlayStatus*c=slay.state.cards+k;snprintf(text,sizeof(text),"%s %u/%u - %.90s",c->dead?"DEAD":"Uses",c->used<slay_use_limit(&slay.state)?slay_use_limit(&slay.state)-c->used:0,slay_use_limit(&slay.state),slay_names[k]);}
  }
  menu_labels(dialog,i,text,item<count);
 }
 menu_labels(dialog,5,"Previous page",page>0);menu_labels(dialog,6,"Next page",(page+1)*5<count);
}
