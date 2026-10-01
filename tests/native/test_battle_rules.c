// Exercise request/stage lifetimes and native mutation policy with ABI fixtures.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "castle/state.h"
#include "rogue/rogue.h"
static Slay slay;
static unsigned slay_master(unsigned id){return id;}
static CastleEngine *engine=(CastleEngine*)1;
static int state_error;
static uint32_t active_event=485601,active_quest=4856001,active_request=1;
static uintptr_t gamebase;
static CastleRules settings;
CastleRules castle_active_rules(CastleEngine *e){(void)e;return settings;}
static int integer(void *p){int n;memcpy(&n,p,4);return n;}
static void write_integer(void *p,int n){memcpy(p,&n,4);}
static uint32_t stage=485600101;
static void *test_game(void){return &stage;}
#define A_INT_GET 0
#define A_UINT_GET 0
#define A_INT_SET ((uintptr_t)write_integer-(uintptr_t)integer)
#define A_GAME ((uintptr_t)test_game-(uintptr_t)integer)
#define O_GAME_STAGE 0
#define O_HP 0x3f0
#define LOG(...) ((void)0)
static void *hook_function(uintptr_t a,void*b,const unsigned char*c,unsigned d){(void)a;(void)b;(void)c;(void)d;return NULL;}
#include "castle/battle_rules.h"
static void hp_set(void *p,int value){write_integer((char*)p+O_HP,value);}
static void fresh_enemy(void *p,unsigned level,void *master){
 (void)level;(void)master;write_integer((char*)p+RULE_MAX_HP,1000);hp_set(p,1000);
 float atk=240;memcpy((char*)p+RULE_ATK,&atk,4);
}
static float shown(void *p,unsigned offset){float value;memcpy(&value,(char*)p+offset,4);return value;}
static void display(void *p,float hp,float delta){memcpy((char*)p+RULE_HP_DISPLAY,&hp,4);memcpy((char*)p+RULE_HP_DELTA,&delta,4);}
static void prepare(unsigned char *p,int hp,int mp){write_integer(p+RULE_MAX_HP,2000);hp_set(p,hp);write_integer(p+RULE_MP,mp);display(p,(float)hp,17);}
int main(void){
 assert(sizeof(void*)==8);gamebase=(uintptr_t)integer;
 rule_hp_original=hp_set;rule_enemy_original=fresh_enemy;rule_integer_original=write_integer;
 settings=castle_rules_default();settings.ascension=7;settings.forbid_healing=1;
 unsigned char a[0x2000]={0},b[0x2000]={0},c[0x2000]={0},next[0x2000]={0},enemy[0x2000]={0};
 prepare(a,875,399);prepare(b,1001,201);prepare(c,1,1);
 rule_player_ready(a,11,stage);rule_player_ready(b,12,stage);rule_player_ready(c,13,stage);
 assert(integer(a+O_HP)==437&&integer(a+RULE_MP)==120&&integer(a+RULE_MAX_HP)==2000);
 assert(integer(b+O_HP)==500&&integer(b+RULE_MP)==100);
 assert(integer(c+O_HP)==1&&integer(c+RULE_MP)==0);
 assert(shown(a,RULE_HP_DISPLAY)==437&&shown(a,RULE_HP_DELTA)==0);
 assert(shown(b,RULE_HP_DISPLAY)==500&&shown(b,RULE_HP_DELTA)==0);
 // Switching/revisiting must not clear an ongoing native damage animation.
 display(a,450,-13);
 rule_player_ready(a,11,stage);assert(integer(a+O_HP)==437);
 assert(shown(a,RULE_HP_DISPLAY)==450&&shown(a,RULE_HP_DELTA)==-13);
 rule_hp_set(a,900);assert(integer(a+O_HP)==437);
 rule_integer_set(a+O_HP,900);assert(integer(a+O_HP)==437);
 rule_integer_set(a+RULE_MP,300);assert(integer(a+RULE_MP)==300);
 rule_hp_set(a,200);assert(integer(a+O_HP)==200);
 write_integer(a+RULE_MP,300);assert(integer(a+RULE_MP)==300);
 stage++;prepare(next,200,300);rule_player_ready(next,11,stage);
 rule_integer_set(a+O_HP,900);assert(integer(a+O_HP)==900);
 assert(integer(next+O_HP)==200&&integer(next+RULE_MP)==300);
 assert(shown(next,RULE_HP_DISPLAY)==200&&shown(next,RULE_HP_DELTA)==17);
 rule_hp_set(next,201);assert(integer(next+O_HP)==200);
 rule_enemy_init(enemy,100,NULL);assert(integer(enemy+RULE_MAX_HP)==2000&&integer(enemy+O_HP)==2000);
 float atk;memcpy(&atk,enemy+RULE_ATK,4);assert(atk==360);
 rule_enemy_init(enemy,100,NULL);assert(integer(enemy+RULE_MAX_HP)==2000);
 memcpy(&atk,enemy+RULE_ATK,4);assert(atk==360);
 enemy[RULE_IS_BOSS]=1;rule_enemy_init(enemy,100,NULL);assert(integer(enemy+RULE_MAX_HP)==1500);
 rule_hp_set(enemy,1600);assert(integer(enemy+O_HP)==1600);
 active_request++;prepare(next,1000,400);rule_player_ready(next,11,stage);
 assert(integer(next+O_HP)==500&&integer(next+RULE_MP)==120);
 assert(shown(next,RULE_HP_DISPLAY)==500&&shown(next,RULE_HP_DELTA)==0);
 active_request++;settings.ascension=4;prepare(next,1001,255);rule_player_ready(next,11,stage);
 assert(integer(next+O_HP)==750&&shown(next,RULE_HP_DISPLAY)==750&&shown(next,RULE_HP_DELTA)==0);
 assert(integer(next+RULE_MAX_HP)==2000&&integer(next+RULE_MP)==127);
 active_request++;settings.ascension=0;prepare(next,1001,255);rule_player_ready(next,11,stage);
 assert(integer(next+O_HP)==1001&&shown(next,RULE_HP_DISPLAY)==1001&&shown(next,RULE_HP_DELTA)==17);
 active_request=0;rule_hp_set(next,1000);assert(integer(next+O_HP)==1000);
 rule_enemy_init(enemy,100,NULL);assert(integer(enemy+RULE_MAX_HP)==1000);
 active_event=SLAY_EVENT;active_request=90;settings=castle_rules_default();settings.ascension=7;
 slay.count=1;slay.state.count=1;slay.state.ids[0]=11;slay.state.cards[0].owned=1;slay.state.active=1;slay.state.ascension=7;
 prepare(next,1000,400);rule_player_ready(next,11,stage);
 assert(integer(next+O_HP)==1000&&integer(next+RULE_MP)==400);
 rule_enemy_init(enemy,100,NULL);assert(integer(enemy+RULE_MAX_HP)==1000);memcpy(&atk,enemy+RULE_ATK,4);assert(atk==360);
 active_request++;slay.state.ascension=5;slay.state.inherit=1;slay.state.cards[0].seen=1;slay.state.cards[0].hp=480;slay.state.cards[0].mp=70;
 prepare(next,1000,400);rule_player_ready(next,11,stage);assert(integer(next+O_HP)==480&&integer(next+RULE_MP)==70);
 assert(!slay.state.attempt_damage&&!slay.state.attempt_healing);
 settings.forbid_healing=1;rule_integer_set(next+O_HP,500);assert(integer(next+O_HP)==480&&!slay.state.attempt_healing);
 rule_integer_set(next+O_HP,300);assert(slay.state.attempt_damage==180);
 settings.forbid_healing=0;rule_integer_set(next+O_HP,450);assert(slay.state.attempt_healing==150);
 stage++;rule_integer_set(next+O_HP,500);assert(slay.state.attempt_healing==150);
 puts("PASS: one-time entry resources, stage inheritance, player-only healing guard, fresh enemy/boss recomputation");
 return 0;
}
