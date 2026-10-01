#include "rules.h"
#include <limits.h>
CastleRules castle_rules_default(void){CastleRules r={0};r.revision=CASTLE_RULES_REVISION;return r;}
int castle_rules_valid(const CastleRules*r){
 if(!r||r->revision!=CASTLE_RULES_REVISION||r->ascension>7||r->card_use>2||
    r->max_party>2||r->person_enabled>1||r->job_enabled>1||r->element_enabled>1||r->forbid_healing>1)return 0;
 if(r->job_mask&~0xffeu||r->element_mask&~0xfeu||r->rarity_mask&~0x7eu)return 0;
 if(r->person_mask[0]&~0x1fffffffu||r->person_mask[1]||r->person_mask[2]||r->person_mask[3]||r->ability_mask&~0x1ffffeu)return 0;
 if(r->person_enabled&&!(r->person_mask[0]|r->person_mask[1]|r->person_mask[2]|r->person_mask[3]))return 0;
 if(r->job_enabled&&!r->job_mask)return 0;
 if(r->element_enabled&&!r->element_mask)return 0;
 return 1;
}
CastleFactors castle_rules_factors(const CastleRules*r){
 CastleFactors f={10000,10000,10000,10000,10000,0};
 unsigned n=r?r->ascension:0;
 if(n>=1){f.enemy_hp=15000;f.boss_hp=12500;}
 if(n>=2)f.initial_hp=7500;
 if(n>=3)f.initial_mp=5000;
 if(n>=4){f.enemy_hp=20000;f.boss_hp=15000;}
 if(n>=5)f.initial_hp=5000;
 if(n>=6)f.mp_cap=120;
 if(n>=7)f.enemy_atk=15000;
 return f;
}
uint32_t castle_rules_card(const CastleRules*r,const CastleCardFacts*f){
 uint32_t reason=0,needed=(r->person_enabled?CASTLE_FACT_PERSON:0)|(r->job_enabled?CASTLE_FACT_JOB:0)|
  (r->element_enabled?CASTLE_FACT_ELEMENT:0)|(r->rarity_mask?CASTLE_FACT_RARITY:0)|(r->ability_mask?CASTLE_FACT_ABILITY:0);
 if(!f)return needed?CASTLE_DENY_UNKNOWN:0;
 if((f->known&needed)!=needed)reason|=CASTLE_DENY_UNKNOWN;
 if(r->person_enabled&&(f->known&CASTLE_FACT_PERSON)&&
    !((r->person_mask[0]&f->person_mask[0])|(r->person_mask[1]&f->person_mask[1])|
      (r->person_mask[2]&f->person_mask[2])|(r->person_mask[3]&f->person_mask[3])))reason|=CASTLE_DENY_PERSON;
 if(r->job_enabled&&(f->known&CASTLE_FACT_JOB)&&(f->job>11||!(r->job_mask&(1u<<f->job))))reason|=CASTLE_DENY_JOB;
 if(r->element_enabled&&(f->known&CASTLE_FACT_ELEMENT)&&(f->element>7||!(r->element_mask&(1u<<f->element))))reason|=CASTLE_DENY_ELEMENT;
 if(r->rarity_mask&&(f->known&CASTLE_FACT_RARITY)&&(f->rarity>6||!f->rarity))reason|=CASTLE_DENY_UNKNOWN;
 else if(r->rarity_mask&&(f->known&CASTLE_FACT_RARITY)&&(r->rarity_mask&(1u<<f->rarity)))reason|=CASTLE_DENY_RARITY;
 if(r->ability_mask&&(f->known&CASTLE_FACT_ABILITY)&&(r->ability_mask&f->ability_mask))reason|=CASTLE_DENY_ABILITY;
 return reason;
}
int32_t castle_scale_value(int32_t value,uint32_t factor,int keep_alive){
 if(value<=0)return value;
 uint64_t n=(uint64_t)(uint32_t)value*factor/10000;
 if(n>INT32_MAX)n=INT32_MAX;
 if(!n&&keep_alive)n=1;
 return (int32_t)n;
}
CastleResources castle_initial_resources(const CastleRules*r,int32_t hp,int32_t mp){
 CastleFactors f=castle_rules_factors(r);
 CastleResources v={castle_scale_value(hp,f.initial_hp,1),castle_scale_value(mp,f.initial_mp,0)};
 if(f.mp_cap&&v.mp>(int32_t)f.mp_cap)v.mp=(int32_t)f.mp_cap;
 return v;
}
