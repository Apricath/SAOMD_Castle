// Runtime mutations are limited to the active Castle request. Native instance
// creation/recalculation supplies fresh enemy baselines for every wave.
static void *hook_function(uintptr_t,void*,const unsigned char*,unsigned);
#if defined(__arm__)
#define RULE_ENEMY_INIT 0x81cabc
#define RULE_HP_SET 0x82b940
#define RULE_MAX_HP 0x290
#define RULE_MP 0x688
#define RULE_IS_BOSS 0x115c
#define RULE_ATK 0x98
#define RULE_HP_DISPLAY 0x1428
#define RULE_HP_DELTA 0x142c
#else
#define RULE_ENEMY_INIT 0xf01f74
#define RULE_HP_SET 0xf19d08
#define RULE_MAX_HP 0x3c8
#define RULE_MP 0x838
#define RULE_IS_BOSS 0x1968
#define RULE_ATK 0xc4
#define RULE_HP_DISPLAY 0x1db0
#define RULE_HP_DELTA 0x1db4
#endif
static void (*rule_enemy_original)(void*,unsigned,void*);
static void (*rule_hp_original)(void*,int);
static void (*rule_integer_original)(void*,int);
static uint32_t rule_request,rule_stage,rule_initialized[3];
static void *rule_players[3];
static int rule_int(void *p,unsigned offset){return ((int(*)(void*))(gamebase+A_INT_GET))((char*)p+offset);}
static void rule_set_int(void *p,unsigned offset,int value){((void(*)(void*,int))(gamebase+A_INT_SET))((char*)p+offset,value);}
static int rule_active(void){return engine&&!state_error&&active_request&&active_event&&active_quest;}
static void rule_enemy_init(void *p,unsigned level,void *master){
 rule_enemy_original(p,level,master);
 if(!rule_active())return;
 CastleRules rules=castle_active_rules(engine);CastleFactors f=active_event==SLAY_EVENT?slay_factors(rules.ascension):castle_rules_factors(&rules);
 int boss=*((unsigned char*)p+RULE_IS_BOSS)!=0;
 unsigned factor=boss?f.boss_hp:f.enemy_hp;
 int hp=rule_int(p,O_HP),max=rule_int(p,RULE_MAX_HP);
 if(factor!=10000&&max>0){
  int scaled_max=castle_scale_value(max,factor,1),scaled_hp=castle_scale_value(hp,factor,1);
  rule_set_int(p,RULE_MAX_HP,scaled_max);rule_hp_original(p,scaled_hp);
  LOG("RULE ENEMY request=%u boss=%d level=%u maxHp=%d->%d hp=%d->%d",active_request,boss,level,max,scaled_max,hp,scaled_hp);
 }
 if(f.enemy_atk!=10000){
  float value;memcpy(&value,(char*)p+RULE_ATK,4);
  if(value>=0&&value<=2147483647.0f){
   float scaled=value*(f.enemy_atk/10000.0f);memcpy((char*)p+RULE_ATK,&scaled,4);
   LOG("RULE ENEMY ATK request=%u base=%.2f->%.2f",active_request,value,scaled);
  }else {state_error=1;LOG("Invalid enemy ATK baseline; Castle rules blocked");}
 }
}
static int rule_limit_hp(void *p,int value){
 if(rule_active()&&rule_request==active_request&&castle_active_rules(engine).forbid_healing){
  // Only registered players in this fully loaded stage: construction and state
  // inheritance are not healing, and enemy HP changes must remain untouched.
  char *game=((void*(*)(void))(gamebase+A_GAME))();
  uint32_t stage=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_STAGE);
  if(stage==rule_stage)for(unsigned i=0;i<3;i++)if(rule_players[i]==p){
   int current=rule_int(p,O_HP);if(value>current)value=current;break;
  }
 }
 return value;
}
static void rule_hp_set(void *p,int value){
 rule_hp_original(p,rule_limit_hp(p,value));
}
static void rule_integer_set(void *field,int value){
 // The encrypted integer setter also covers direct HP writes (regen/items).
 // Compare addresses first: the vast majority of integer writes are unrelated.
 if(rule_active()&&rule_request==active_request){
  for(unsigned i=0;i<3;i++)if(rule_players[i]&&(char*)rule_players[i]+O_HP==field){
   value=rule_limit_hp(rule_players[i],value);
   char*game=((void*(*)(void))(gamebase+A_GAME))();
   unsigned stage=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+O_GAME_STAGE);
   if(active_event==SLAY_EVENT&&stage==rule_stage){int before=rule_int(rule_players[i],O_HP);rule_integer_original(field,value);
    slay_hp_event(&slay,slay_master(rule_initialized[i]),before,rule_int(rule_players[i],O_HP));return;
   }break;
  }
 }
 rule_integer_original(field,value);
}
static void rule_player_ready(void *p,uint32_t id,uint32_t stage){
 if(rule_request!=active_request){rule_request=active_request;rule_stage=0;memset(rule_initialized,0,sizeof(rule_initialized));memset(rule_players,0,sizeof(rule_players));}
 if(rule_stage!=stage){rule_stage=stage;memset(rule_players,0,sizeof(rule_players));}
 int found=-1,empty=-1;
 for(unsigned i=0;i<3;i++){if(rule_initialized[i]==id)found=(int)i;if(!rule_initialized[i]&&empty<0)empty=(int)i;}
 if(found>=0){rule_players[found]=p;return;}
 if(empty<0)return;
 // Called at the first ready frame after the native scene update has finished
 // equipment/passive/opening initialization, once per owned card and request.
 CastleRules r=castle_active_rules(engine);int hp=rule_int(p,O_HP),mp=rule_int(p,RULE_MP);
 if(hp<=0)return;
 CastleResources value=active_event==SLAY_EVENT?slay_resources(&slay,slay_master(id),hp,mp):castle_initial_resources(&r,hp,mp);
 if(value.hp!=hp){
  rule_hp_original(p,value.hp);
  // Entry resources are an initial condition, not a hit/heal event. The base
  // setter skips BattlePlayer's animated HP cache; align it once, without
  // invoking the player setter's combat side effects or altering later fades.
  float shown=(float)rule_int(p,O_HP),delta=0;
  memcpy((char*)p+RULE_HP_DISPLAY,&shown,sizeof(shown));
  memcpy((char*)p+RULE_HP_DELTA,&delta,sizeof(delta));
 }
 if(value.mp!=mp)rule_set_int(p,RULE_MP,value.mp);
 rule_initialized[empty]=id;rule_players[empty]=p;
 LOG("RULE ENTRY request=%u stage=%u card=%u hp=%d->%d mp=%d->%d",active_request,stage,id,hp,value.hp,mp,value.mp);
}
static int install_battle_rules(uintptr_t base){
#if defined(__arm__)
 // Whole instructions, stack/register only; the last VPUSH ends at +10.
 const unsigned char enemy[]={0x2d,0xe9,0xf0,0x4f,0x81,0xb0,0x2d,0xed,0x10,0x8b};
 const unsigned char hp[]={0x2d,0xe9,0xf0,0x41,0x84,0xb0,0x04,0x46};
 const unsigned char integer[]={0x2d,0xe9,0xf0,0x4b,0x84,0xb0,0x04,0x46};
#else
 const unsigned char enemy[]={0xef,0x3b,0xb6,0x6d,0xed,0x33,0x01,0x6d,0xeb,0x2b,0x02,0x6d,0xe9,0x23,0x03,0x6d};
 const unsigned char hp[]={0xfa,0x67,0xbb,0xa9,0xf8,0x5f,0x01,0xa9,0xf6,0x57,0x02,0xa9,0xf4,0x4f,0x03,0xa9};
 const unsigned char integer[]={0xfc,0x6f,0xba,0xa9,0xfa,0x67,0x01,0xa9,0xf8,0x5f,0x02,0xa9,0xf6,0x57,0x03,0xa9};
#endif
 uintptr_t integer_entry=(base+A_INT_SET)&~(uintptr_t)1;
 // Validate all entries before mutating any of them.
 if(memcmp((void*)(base+RULE_ENEMY_INIT),enemy,sizeof(enemy))||memcmp((void*)(base+RULE_HP_SET),hp,sizeof(hp))||memcmp((void*)integer_entry,integer,sizeof(integer)))return 0;
 rule_integer_original=(void(*)(void*,int))hook_function(integer_entry,(void*)rule_integer_set,integer,sizeof(integer));
 if(!rule_integer_original)return 0;
 rule_hp_original=(void(*)(void*,int))hook_function(base+RULE_HP_SET,(void*)rule_hp_set,hp,sizeof(hp));
 if(!rule_hp_original)return 0;
 rule_enemy_original=(void(*)(void*,unsigned,void*))hook_function(base+RULE_ENEMY_INIT,(void*)rule_enemy_init,enemy,sizeof(enemy));
 return rule_enemy_original!=NULL;
}
