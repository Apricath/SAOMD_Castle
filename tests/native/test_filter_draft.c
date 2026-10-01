#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "castle/rules.h"
#include "castle/filter_draft.h"
int main(void){
 CastleRules parent=castle_rules_default(),before;
 parent.ascension=7;parent.forbid_healing=1;parent.ability_mask=1u<<10;
 before=parent;CastleFilterDraft d;
 castle_filter_begin(&d,1,&parent);d.value.person_enabled=1;
 assert(!castle_filter_valid(&d));assert(!castle_filter_apply(&d,&parent));
 castle_filter_toggle(&d,28);assert(castle_filter_selected(&d,28));
 assert(!memcmp(&parent,&before,sizeof(parent))); // cancel discards child
 assert(castle_filter_apply(&d,&parent));assert(parent.person_enabled&&parent.person_mask[0]==1u<<28);
 assert(parent.ascension==7&&parent.forbid_healing&&parent.ability_mask==1u<<10);
 castle_filter_begin(&d,1,&parent);castle_filter_all(&d,1);assert(d.value.person_mask[0]==0x1fffffffu);
 castle_filter_all(&d,0);assert(!castle_filter_valid(&d));d.value.person_enabled=0;
 assert(castle_filter_apply(&d,&parent));assert(!parent.person_enabled&&!parent.person_mask[0]);
 castle_filter_begin(&d,7,&parent);castle_filter_toggle(&d,0);castle_filter_toggle(&d,19);
 assert(castle_filter_selected(&d,0)&&castle_filter_selected(&d,19));
 before=parent;assert(parent.ability_mask==1u<<10);
 assert(castle_filter_apply(&d,&parent));assert(parent.ability_mask==((1u<<1)|(1u<<10)|(1u<<20)));
 before.ability_mask=parent.ability_mask;assert(!memcmp(&parent,&before,sizeof(parent)));
 castle_filter_all(&d,1);assert(d.value.ability_mask==0x1ffffeu);
 castle_filter_all(&d,0);assert(castle_filter_valid(&d));assert(castle_filter_apply(&d,&parent));assert(!parent.ability_mask);
 castle_filter_toggle(&d,20);assert(!d.value.ability_mask);
 for(unsigned key=2;key<=4;key++){
  castle_filter_begin(&d,key,&parent);before=parent;
  if(key<4){castle_filter_enable(&d);assert(!castle_filter_valid(&d));}
  castle_filter_toggle(&d,0);castle_filter_toggle(&d,castle_filter_count(&d)-1);
  assert(castle_filter_selected(&d,0));assert(!memcmp(&parent,&before,sizeof(parent)));
  assert(castle_filter_apply(&d,&parent));
  if(key==2){assert(parent.job_enabled&&parent.job_mask==((1u<<1)|(1u<<11)));before.job_enabled=parent.job_enabled;before.job_mask=parent.job_mask;}
  if(key==3){assert(parent.element_enabled&&parent.element_mask==((1u<<1)|(1u<<7)));before.element_enabled=parent.element_enabled;before.element_mask=parent.element_mask;}
  if(key==4){assert(parent.rarity_mask==((1u<<1)|(1u<<6)));before.rarity_mask=parent.rarity_mask;}
  assert(!memcmp(&parent,&before,sizeof(parent)));
  castle_filter_all(&d,1);assert(*castle_filter_mask(&d)==(((1u<<castle_filter_count(&d))-1)<<1));
  castle_filter_all(&d,0);assert(castle_filter_valid(&d)==(key==4));
 }
 puts("PASS: category isolation, confirm/cancel, Other, empty allow-list, disabled allow-list, all/none and Ability polarity masks");
 return 0;
}
