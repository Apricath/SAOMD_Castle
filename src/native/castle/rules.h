#ifndef CASTLE_RULES_H
#define CASTLE_RULES_H
#include <stdint.h>
enum {CASTLE_RULES_REVISION=1, CASTLE_RULES_NORMAL=0,
 CASTLE_USE_DEFAULT=0,CASTLE_USE_SECTION=1,CASTLE_USE_TOWER=2};
enum {CASTLE_FACT_PERSON=1,CASTLE_FACT_JOB=2,CASTLE_FACT_ELEMENT=4,
 CASTLE_FACT_RARITY=8,CASTLE_FACT_ABILITY=16};
enum {CASTLE_DENY_UNKNOWN=1,CASTLE_DENY_PERSON=2,CASTLE_DENY_JOB=4,
 CASTLE_DENY_ELEMENT=8,CASTLE_DENY_RARITY=16,CASTLE_DENY_ABILITY=32,
 CASTLE_DENY_COUNT=64};
typedef struct {
 uint32_t revision,ascension,card_use,max_party;
 uint32_t person_enabled,person_mask[4],job_enabled,job_mask;
 uint32_t element_enabled,element_mask,rarity_mask,ability_mask,forbid_healing;
} CastleRules;
typedef struct {
 uint32_t known,master_id,person_mask[4],job,element,rarity,ability_mask;
} CastleCardFacts;
typedef struct {uint32_t enemy_hp,boss_hp,enemy_atk,initial_hp,initial_mp,mp_cap;} CastleFactors;
typedef struct {int32_t hp,mp;} CastleResources;
int castle_rules_valid(const CastleRules*);
CastleRules castle_rules_default(void);
CastleFactors castle_rules_factors(const CastleRules*);
uint32_t castle_rules_card(const CastleRules*,const CastleCardFacts*);
int32_t castle_scale_value(int32_t value,uint32_t basis_points,int keep_alive);
CastleResources castle_initial_resources(const CastleRules*,int32_t hp,int32_t mp);
#endif
