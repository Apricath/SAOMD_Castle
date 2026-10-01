#include "rogue/rogue.h"
#include "rogue/entrance_rules.h"
#include <rogue_catalog.h>
#include "castle/state.h"
#include "rogue/result_rules.h"
#include <rogue_encounters.h>
#include "rogue/encounter_rules.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static Slay a,b;
static unsigned available(Slay*r,uint32_t*out){
 unsigned n=0;for(unsigned i=0;i<r->count&&n<3;i++){
  SlayStatus*c=r->state.cards+i;if(slay_card_available(c,slay_use_limit(&r->state)))out[n++]=r->state.ids[i];
 }return n;
}
int main(int argc,char**argv){
 SlayStatus eligible={1,0,0,0,0,0};assert(slay_card_available(&eligible,2));
 eligible.used=1;assert(slay_card_available(&eligible,2));eligible.used=2;assert(!slay_card_available(&eligible,2));
 eligible.used=0;eligible.dead=1;assert(!slay_card_available(&eligible,2));eligible.dead=0;eligible.owned=0;assert(!slay_card_available(&eligible,2));
 assert(!slay_card_available(NULL,2));
 CastleResult result=slay_result_scored(SLAY_FIRST+1,45,0);
 assert(result.valid&&result.seconds==45&&result.rank==1&&result.trophies==7);
 assert(slay_result_scored(SLAY_FIRST,1800,0).trophies==6);
 assert(slay_result_scored(SLAY_FIRST,2400,0).trophies==4);
 assert(slay_result_scored(SLAY_FIRST,3600,1).rank==4);
 assert(slay_result_scored(SLAY_FIRST,45,1).trophies==3);
 assert(!slay_result_scored(SLAY_FIRST,NAN,0).valid);
 assert(!slay_result_scored(SLAY_FIRST,-1,0).valid);
 // Section descriptors must never unlock a future section or arbitrary pair.
 assert(slay_entrance_unlocked(SLAY_FIRST,SLAY_FIRST+4));
 assert(!slay_entrance_unlocked(SLAY_FIRST,SLAY_FIRST+9));
 assert(!slay_entrance_unlocked(SLAY_FIRST,SLAY_FIRST+1));
 assert(slay_entrance_unlocked(SLAY_FIRST+5,SLAY_FIRST+9));
 assert(!slay_entrance_unlocked(SLAY_FIRST+5,SLAY_FIRST+4));
 assert(slay_entrance_unlocked(SLAY_FIRST+10,SLAY_FIRST+14));
 assert(!slay_entrance_unlocked(0,SLAY_FIRST+14));
 assert(argc==2);unsigned count=sizeof(slay_catalog)/sizeof(*slay_catalog);remove(argv[1]);
 assert(!slay_open(&a,argv[1],slay_catalog,count,42));
 unsigned seen[SLAY_ENCOUNTER_COUNT]={0};
 for(unsigned seed=1;seed<1000;seed++){
  SlayState sample=a.state;sample.seed=seed;
  for(unsigned floor=0;floor<SLAY_FLOORS;floor++){
   sample.floors[floor].element=1+(floor/2)%7;
   const SlayEncounter*e=slay_encounter_for(&sample,floor);assert(e);
   assert(e->boss==floor%2&&e->element==sample.floors[floor].element);
   assert(e==slay_encounter_for(&sample,floor));seen[e-slay_encounters]=1;
  }
 }
 for(unsigned i=0;i<SLAY_ENCOUNTER_COUNT;i++)assert(seen[i]);
 SlayState initial=a.state;unsigned owned=0,fours=0;uint32_t rewards[SLAY_REWARDS];
 for(unsigned i=0;i<count;i++){owned+=a.state.cards[i].owned;if(slay_catalog[i].rarity==4)fours+=a.state.cards[i].owned;}
 assert(owned==63&&fours==7);
 memcpy(rewards,a.state.rewards,sizeof(rewards));
 for(unsigned i=0;i<SLAY_REWARDS;i++){
  assert(!slay_status(&a,rewards[i])->owned);
  for(unsigned j=0;j<i;j++)assert(rewards[i]!=rewards[j]);
 }
 assert(!slay_new(&a,42));assert(!memcmp(initial.rewards,a.state.rewards,sizeof(rewards)));
 assert(!memcmp(initial.floors,a.state.floors,sizeof(initial.floors)));
 // FIX5 has a fresh compact save; no legacy migration path.
 assert(a.state.version==3&&a.state.content==4);
 for(unsigned q=0;q<SLAY_PAIRS-1;q++)for(unsigned j=0;j<3;j++){
  unsigned id=a.state.rewards[q][j],rarity=0;
  for(unsigned k=0;k<count;k++)if(slay_catalog[k].id==id)rarity=slay_catalog[k].rarity;
  assert(rarity==(q<4?4:q<9?5:6));
 }
 // Both new Tags enforce entry, persist, and cannot change after entry.
 uint32_t tag_ids[3];assert(available(&a,tag_ids)==3);
 assert(!slay_rules(&a,0,1,0,0,1));
 assert(slay_begin(&a,SLAY_FIRST,tag_ids,2,1));
 assert(!slay_begin(&a,SLAY_FIRST,tag_ids,1,1));
 assert(!slay_card_available(slay_status(&a,tag_ids[0]),slay_use_limit(&a.state)));
 assert(slay_rules(&a,0,0,0,0,0));
 assert(!slay_finish(&a,1,0));
 assert(!slay_open(&b,argv[1],slay_catalog,count,17));
 assert(b.state.party_limit==1&&b.state.use_once==1);
 assert(slay_begin(&b,SLAY_FIRST,tag_ids,1,2)==-2);
 assert(!slay_begin(&b,SLAY_FIRST,tag_ids+1,1,2));
 assert(!slay_new(&a,42));assert(!slay_rules(&a,0,2,0,0,0));
 assert(slay_begin(&a,SLAY_FIRST,tag_ids,3,1));
 assert(!slay_begin(&a,SLAY_FIRST,tag_ids,2,1));
 assert(!slay_finish(&a,1,0));
 assert(!slay_begin(&a,SLAY_FIRST,tag_ids,2,2));
 assert(!slay_finish(&a,2,0));
 assert(slay_begin(&a,SLAY_FIRST,tag_ids,2,3)==-2);
 assert(!slay_new(&a,42));
 assert(!slay_rules(&a,5,0,1,1,0));uint32_t ids[3];assert(available(&a,ids)==3);
 assert(slay_begin(&a,SLAY_FIRST+1,ids,3,1));
 assert(!slay_begin(&a,SLAY_FIRST,ids,3,1));assert(slay_rules(&a,0,0,0,0,0));
 CastleResources v=slay_resources(&a,ids[0],1000,300);assert(v.hp==500&&v.mp==300);
 slay_resources_observe(&a,ids[0],320,140);v=slay_resources(&a,ids[0],1000,300);assert(v.hp==320&&v.mp==140);
 slay_hp_event(&a,ids[0],320,-200);slay_hp_event(&a,ids[1],500,550);
 assert(a.state.attempt_damage==320&&a.state.attempt_healing==50);
 assert(!slay_dead(&a,ids[0]));a.state.attempt_seconds=50;
 assert(!slay_finish(&a,1,0));assert(!a.state.checkpoint&&!a.state.seconds&&!a.state.damage&&!a.state.healing);
 assert(slay_status(&a,ids[0])->dead&&slay_status(&a,ids[1])->used==1);
 assert(!slay_open(&b,argv[1],slay_catalog,count,17));assert(!memcmp(&a.state,&b.state,sizeof(a.state)));
 assert(available(&a,ids)==3);assert(!slay_begin(&a,SLAY_FIRST,ids,3,2));
 slay_resources_observe(&a,ids[0],220,110);assert(!slay_save(&a));
 assert(!slay_open(&b,argv[1],slay_catalog,count,17));assert(!b.state.active&&!b.state.checkpoint);
 assert(slay_status(&b,ids[0])->used==2&&slay_status(&b,ids[0])->hp==220);
 assert(!slay_new(&a,98765));
 for(unsigned q=0;q<SLAY_PAIRS;q++){
  assert(available(&a,ids)==3);assert(!slay_begin(&a,SLAY_FIRST+q,ids,3,q+1));
  a.state.attempt_seconds=10;a.state.attempt_damage=20;a.state.attempt_healing=3;
  assert(!slay_finish(&a,q+1,1));SlayState done=a.state;
  assert(!slay_finish(&a,q+1,1));assert(!memcmp(&done,&a.state,sizeof(done)));
  assert(a.state.checkpoint==q+1);
 }
 assert(a.state.ended&&a.state.seconds==150&&a.state.damage==300&&a.state.healing==45);
 assert(!a.state.last_rewards[0]);assert(slay_begin(&a,SLAY_FIRST,ids,3,31));
 assert(slay_factors(7).enemy_hp==10000&&slay_factors(7).initial_hp==10000&&slay_factors(7).enemy_atk==15000);
 assert(slay_factors(4).initial_mp==10000&&slay_factors(4).boss_hp==15000);
 assert(slay_factors(6).mp_cap==120);
 puts("Slay: seeded uniqueness, capacity, 15 pairs, uses/deaths, rollback, carry, restart and idempotent rewards PASS");
 (void)slay_names;
 return 0;
}
