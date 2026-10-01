#ifndef CASTLE_STATE_H
#define CASTLE_STATE_H
#include <stddef.h>
#include <stdint.h>
#include "rules.h"
typedef struct {uint32_t id,attribute;} CastleCard;
typedef struct {uint32_t used,dead;} CastleCardStatus;
typedef struct {uint32_t trophies,rank,clears;float best_seconds;} CastleScore;
typedef struct {uint32_t quest,rank,trophies,valid;float seconds;} CastleResult;
typedef int (*CastleCommit)(const void*,size_t,void*);
enum { CASTLE_OK=0,CASTLE_BAD_QUEST=1,CASTLE_BAD_PARTY=2,CASTLE_BUSY=3,
 CASTLE_CARD_BLOCKED=4,CASTLE_STORAGE=5,CASTLE_BAD_SAVE=6,CASTLE_STALE=7,
 CASTLE_RULES_FROZEN=8,CASTLE_BAD_RULES=9,CASTLE_TAG_BLOCKED=10 };
enum { CASTLE_RETREAT=0,CASTLE_CLEAR=1,CASTLE_DEFEAT=2,CASTLE_INTERRUPTED=3 };
typedef struct CastleEngine CastleEngine;
CastleEngine *castle_create(const void *saved,size_t size,CastleCommit,void *context);
void castle_destroy(CastleEngine*);
uint32_t castle_current(CastleEngine*,uint32_t event,uint32_t section_quest);
uint32_t castle_frontier(CastleEngine*,uint32_t event);
uint32_t castle_resume_quest(CastleEngine*,uint32_t event);
uint32_t castle_resume_entry(CastleEngine*,uint32_t event,uint32_t selected);
uint32_t castle_cleared_floor(CastleEngine*,uint32_t event);
int castle_unlocked(CastleEngine*,uint32_t event,uint32_t section_quest);
int castle_reset_all(CastleEngine*,uint32_t event);
int castle_started(CastleEngine*,uint32_t section_quest);
CastleCardStatus castle_card_status(CastleEngine*,uint32_t section_quest,CastleCard);
int castle_begin(CastleEngine*,uint32_t event,uint32_t quest,const CastleCard*,uint32_t count,uint32_t request);
int castle_dead(CastleEngine*,uint32_t request,CastleCard);
int castle_finish(CastleEngine*,uint32_t request,uint32_t outcome);
unsigned castle_rank(uint32_t quest,float seconds);
CastleScore castle_score(CastleEngine*,uint32_t quest);
CastleResult castle_result(CastleEngine*);
int castle_finish_scored(CastleEngine*,uint32_t request,uint32_t outcome,float seconds,uint32_t deaths);
int castle_reset(CastleEngine*,uint32_t event,uint32_t section_quest);
int castle_recover(CastleEngine*);
uint32_t castle_next_request(CastleEngine*);
int castle_test_prepare(CastleEngine*,uint32_t event,uint32_t quest,int completed);
CastleRules castle_rules(CastleEngine*,uint32_t event);
CastleRules castle_active_rules(CastleEngine*);
int castle_can_change_rules(CastleEngine*,uint32_t event);
int castle_set_rules(CastleEngine*,uint32_t event,const CastleRules*);
unsigned castle_card_limit(CastleEngine*,uint32_t event);
uint32_t castle_run_id(CastleEngine*,uint32_t event);
int castle_begin_checked(CastleEngine*,uint32_t event,uint32_t quest,const CastleCard*,
 const CastleCardFacts*,uint32_t count,uint32_t request,uint32_t *reason);
#endif
