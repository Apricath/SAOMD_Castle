#ifndef OFFLINE_SCOUT_H
#define OFFLINE_SCOUT_H
#include <stdint.h>
#include "scout_rates.h"
#define SCOUT_POOL_ID 29991u
#define SCOUT_COUNT 59u
#define SCOUT_MAX_DRAW 11u
#define SCOUT_REPLACE_ITEM 2003u
typedef struct {uint32_t id,rarity;} ScoutCard;
typedef struct {uint32_t id,rarity,owned,replacement;} ScoutResult;
typedef struct {
 uint64_t request,owned;
 uint32_t count,crystals;
 ScoutResult results[SCOUT_MAX_DRAW];
} ScoutState;
typedef int (*ScoutRandom)(void*,uint32_t*);
/* Returns 1 for a replay, 0 for a new committed transaction, -1 on failure.
 * Caller serializes requests. No callback or inventory mutation precedes save. */
int scout_draw(const char*,ScoutState*,const ScoutCard*,uint64_t,uint32_t,ScoutRandom,void*);
int scout_load(const char*,ScoutState*);
int scout_store(const char*,const ScoutState*);
int scout_pick(const ScoutCard*,ScoutRandom,void*,unsigned*);
#endif
