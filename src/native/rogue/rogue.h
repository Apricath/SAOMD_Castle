#ifndef SLAY_ROGUE_H
#define SLAY_ROGUE_H
#include <stdint.h>
#include "castle/rules.h"
#define SLAY_EVENT 990101u
#define SLAY_FIRST 9901001u
#define SLAY_CARDS 2048
#define SLAY_PAIRS 15u
#define SLAY_FLOORS 30u
#define SLAY_REWARDS 42u

typedef struct {uint32_t id,rarity,element;} SlayCard;
typedef struct {uint32_t owned,used,dead,seen;int32_t hp,mp;} SlayStatus;
static inline int slay_card_available(const SlayStatus*c,unsigned limit){return c&&c->owned&&!c->dead&&c->used<limit;}
typedef struct {uint32_t enemy,element;} SlayFloor;
typedef struct {
 uint32_t magic,version,content,seed,run,checkpoint,active,request,last_request,last_outcome;
 uint32_t ascension,party_limit,use_once,no_heal,inherit,started,ended,party[3],party_count;
 uint32_t count,ids[SLAY_CARDS],rewards[SLAY_PAIRS-1][3],last_rewards[3],last_quest;
 SlayStatus cards[SLAY_CARDS];SlayFloor floors[SLAY_FLOORS];
 double seconds,damage,healing,attempt_seconds,attempt_damage,attempt_healing;
} SlayState;
static inline unsigned slay_use_limit(const SlayState*s){return s->use_once?1u:2u;}
typedef struct {SlayState state;char path[256];const SlayCard*catalog;unsigned count;} Slay;
int slay_open(Slay*,const char*,const SlayCard*,unsigned,uint32_t);
int slay_new(Slay*,uint32_t);
int slay_save(Slay*);
int slay_rules(Slay*,unsigned,unsigned,unsigned,unsigned,unsigned);
int slay_begin(Slay*,unsigned,const uint32_t*,unsigned,unsigned);
int slay_finish(Slay*,unsigned,unsigned);
int slay_dead(Slay*,uint32_t);
SlayStatus *slay_status(Slay*,uint32_t);
CastleFactors slay_factors(unsigned);
CastleResources slay_resources(Slay*,uint32_t,int,int);
void slay_hp_event(Slay*,uint32_t,int,int);
void slay_resources_observe(Slay*,uint32_t,int,int);
int slay_key(unsigned);
#endif
