// Draft settings stay in memory until the user applies one atomic transaction.
static CastleRules rule_draft;
#include "castle/filter_menu.h"
static const char *const rule_tags[]={"Allowed person Filter","Allowed weapon classes","Allowed attributes","Banned current rarity","Maximum party size","Card use limit","Banned Ability Filter","Forbid all HP recovery"};
static const char *const rule_jobs[]={"","Sword","Dual blades","Rapier","Dagger","Mace","Gun","Bow","Rod","Lance","Shieldblade","Automatic Rifle"};
static const char *const rule_elements[]={"","Non-elemental","Fire","Water","Wind","Holy","Dark","Earth"};
static unsigned rule_count(unsigned key){
 const unsigned sizes[]={8,CASTLE_PERSON_COUNT+1,12,8,6,3,3,CASTLE_ABILITY_COUNT,2};
 return key<sizeof(sizes)/sizeof(sizes[0])?sizes[key]:0;
}
static int rule_choice(unsigned key,unsigned item,char *name,size_t size){
 if(item>=rule_count(key))return 0;
 int on=0;const char *value=NULL;char temp[64];
 switch(key){
 case 0:snprintf(temp,sizeof(temp),"Ascension %u%s",item,item?"":" / Normal");value=temp;on=rule_draft.ascension==item;break;
 case 1:if(!item){value="Enable person restriction";on=rule_draft.person_enabled;}
        else{unsigned i=item-1;value=castle_person_names[i];on=(rule_draft.person_mask[i/32]>>(i%32))&1;}break;
 case 2:if(!item){value="Enable weapon restriction";on=rule_draft.job_enabled;}
        else{value=rule_jobs[item];on=(rule_draft.job_mask>>item)&1;}break;
 case 3:if(!item){value="Enable attribute restriction";on=rule_draft.element_enabled;}
        else{value=rule_elements[item];on=(rule_draft.element_mask>>item)&1;}break;
 case 4:snprintf(temp,sizeof(temp),"Ban %u-star current form",item+1);value=temp;on=(rule_draft.rarity_mask>>(item+1))&1;break;
 case 5:value=item==0?"Normal party size":item==1?"At most 2 characters":"At most 1 character";on=rule_draft.max_party==(item==0?0:item==1?2:1);break;
 case 6:value=item==0?"Default: 2 uses per section":item==1?"Once per section":"Once per entire tower";on=rule_draft.card_use==item;break;
 case 7:value=castle_ability_names[item+1];on=(rule_draft.ability_mask>>(item+1))&1;break;
 case 8:value=item?"Forbid all HP recovery":"Allow normal HP recovery";on=rule_draft.forbid_healing==item;break;
 }
 snprintf(name,size,"[%c] %s",on?'x':' ',value?value:"");return 1;
}
static void rule_menu_labels(void *dialog,unsigned event,unsigned mode,unsigned key,unsigned page){
 char label[128];unsigned count=mode==MENU_RULE_TAGS?8:mode==MENU_RULE_CHOICES?rule_count(key):5;
 for(unsigned i=0;i<5;i++){
  unsigned item=page*5+i;int visible=item<count;label[0]=0;
  if(visible&&mode==MENU_DIFFICULTY){
   if(item==0)snprintf(label,sizeof(label),"Ascension: %u / 7",rule_draft.ascension);
   else if(item==1)snprintf(label,sizeof(label),"Configure optional Tags");
   else if(item==2)snprintf(label,sizeof(label),"Review cumulative effects");
   else if(item==3)snprintf(label,sizeof(label),"Review eligible characters");
   else snprintf(label,sizeof(label),"%s",castle_can_change_rules(engine,event)?"Save rules":"Locked: full tower reset to edit");
  }else if(visible&&mode==MENU_RULE_TAGS)snprintf(label,sizeof(label),"%s",rule_tags[item]);
  else if(visible)rule_choice(key,item,label,sizeof(label));
  menu_labels(dialog,i,label,visible);
 }
 menu_labels(dialog,5,"Previous page",page>0);
 menu_labels(dialog,6,"Next page",(page+1)*5<count);
}
static void rule_toggle(unsigned key,unsigned item){
 if(item>=rule_count(key))return;
 switch(key){
 case 0:rule_draft.ascension=item;break;
 case 1:if(!item)rule_draft.person_enabled^=1;else rule_draft.person_mask[(item-1)/32]^=1u<<((item-1)%32);break;
 case 2:if(!item)rule_draft.job_enabled^=1;else rule_draft.job_mask^=1u<<item;break;
 case 3:if(!item)rule_draft.element_enabled^=1;else rule_draft.element_mask^=1u<<item;break;
 case 4:rule_draft.rarity_mask^=1u<<(item+1);break;
 case 5:rule_draft.max_party=item==0?0:item==1?2:1;break;
 case 6:rule_draft.card_use=item;break;
 case 7:rule_draft.ability_mask^=1u<<(item+1);break;
 case 8:rule_draft.forbid_healing=item;break;
 }
}
static int rule_menu_dispatch(void *period,unsigned event,unsigned mode,unsigned key,unsigned page,unsigned tag){
 if(mode<MENU_DIFFICULTY||mode>MENU_RULE_FILTER)return 0;
 if(!engine||state_error||active_request)return 1;
 if(mode==MENU_RULE_FILTER){
  if(tag==MENU_TAG+1&&castle_can_change_rules(engine,event))castle_filter_apply(&filter_draft,&rule_draft);
  if(tag==MENU_TAG+1||tag==MENU_TAG+2)menu_open(period,event,MENU_RULE_TAGS,0,key==7?1:0,NULL);
  return 1;
 }
 if(tag==MENU_TAG+2){
  if(mode==MENU_RULE_CHOICES)menu_open(period,event,key?MENU_RULE_TAGS:MENU_DIFFICULTY,key?0:1,0,NULL);
  else if(mode!=MENU_DIFFICULTY)menu_open(period,event,MENU_DIFFICULTY,1,0,NULL);
  return 1;
 }
 if(mode==MENU_RULE_SAVE&&tag==MENU_TAG+1){
  int rc=castle_set_rules(engine,event,&rule_draft);
  if(!rc){sync_characters(gamebase);menu_open(period,event,MENU_RULE_SUMMARY,0,0,"Rules saved for this Castle.\nThey will lock at the first valid entry.");}
  else menu_open(period,event,MENU_RULE_SUMMARY,0,0,rc==CASTLE_BAD_RULES?"An enabled allow-list is empty.\nSelect at least one allowed category.\nThe existing rules have not changed.":rc==CASTLE_RULES_FROZEN?"This tower run has already started.\nUse Settings / Reset Castle to unlock.\nThe existing rules have not changed.":"Cannot save rules.\nThe existing rules have not changed.");
  return 1;
 }
 unsigned index=tag-(MENU_TAG+0x10);if(index>=7)return 1;
 if(index>=5){menu_open(period,event,mode,key,index==5?(page?page-1:0):page+1,NULL);return 1;}
 unsigned item=page*5+index;
 if(mode==MENU_RULE_TAGS){if(item<8)menu_open(period,event,castle_filter_size(item+1)?MENU_RULE_FILTER:MENU_RULE_CHOICES,item+1,0,NULL);return 1;}
 if(mode==MENU_RULE_CHOICES){
  if(castle_can_change_rules(engine,event))rule_toggle(key,item);
  menu_open(period,event,mode,key,page,NULL);return 1;
 }
 if(mode!=MENU_DIFFICULTY)return 1;
 if(item==0)menu_open(period,event,MENU_RULE_CHOICES,0,0,NULL);
 else if(item==1)menu_open(period,event,MENU_RULE_TAGS,0,0,NULL);
 else if(item==2){
  CastleFactors f=castle_rules_factors(&rule_draft);char msg[320];
  snprintf(msg,sizeof(msg),"Ascension %u: cumulative effects\nEnemy HP %u%% / Boss HP %u%%\nEnemy ATK %u%%\nEntry current HP %u%% / MP %u%%%s\nPlayer maximum HP / MP stay unchanged.",rule_draft.ascension,f.enemy_hp/100,f.boss_hp/100,f.enemy_atk/100,f.initial_hp/100,f.initial_mp/100,f.mp_cap?" (cap 120)":"");
  menu_open(period,event,MENU_RULE_SUMMARY,0,0,msg);
 }else if(item==3){
  char *api=api_instance(gamebase);uintptr_t *begin=*(uintptr_t**)(api+O_CHARS),*end=*(uintptr_t**)(api+O_CHARS+sizeof(void*));
  unsigned allowed=0,total=0,unknown=0;
  if(end>=begin&&end-begin<=10000)for(;begin<end;begin++)if(*begin){
   CastleCardFacts f=tag_character(gamebase,(void*)*begin);uint32_t why=castle_rules_card(&rule_draft,&f);
   unsigned id=*(unsigned*)((char*)*begin+O_CARD_ID);CastleCardStatus st=castle_card_status(engine,castle_frontier(engine,event),(CastleCard){id,0});
   total++;unknown+=(why&CASTLE_DENY_UNKNOWN)!=0;allowed+=!why&&!st.dead&&st.used<(rule_draft.card_use?1u:2u);
  }
  char msg[256];snprintf(msg,sizeof(msg),"Eligible owned characters: %u / %u\nUnresolved required classification: %u\nIncludes current card uses and deaths.\nEnabled allow-lists must not be empty.",allowed,total,unknown);
  menu_open(period,event,MENU_RULE_SUMMARY,0,0,msg);
 }else if(item==4){
  if(castle_can_change_rules(engine,event))menu_open(period,event,MENU_RULE_SAVE,0,0,NULL);
  else menu_open(period,event,MENU_RULE_SUMMARY,0,0,"Rules are locked for this tower run.\nRetreat and section replay keep the lock.\nSettings / Reset Castle starts a new run.");
 }
 return 1;
}
