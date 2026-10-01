// State transactions are committed before battle entry is permitted.
#include "state.h"
#include <contract.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <scoring.h>
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define MAX_CARDS 60000
#define MAX_EVENTS 12
typedef struct {uint32_t plan,id,attribute,used,dead;} CardEntry;
typedef struct {
 uint32_t magic,version,card_count,active,request,quest,party_count,last_request,last_outcome;
 CastleCard party[3];
 uint32_t current[COUNT(castle_plans)];
 CastleResult result;
 CastleScore scores[COUNT(castle_quests)];
 CardEntry cards[MAX_CARDS];
} SnapshotV3;
typedef struct {uint32_t event,run_id,attempted;CastleRules rules;} EventRules;
typedef struct {
 uint32_t magic,version,card_count,active,request,quest,party_count,last_request,last_outcome;
 CastleCard party[3];
 uint32_t current[COUNT(castle_plans)];
 CastleResult result;
 CastleScore scores[COUNT(castle_quests)];
 EventRules events[MAX_EVENTS];
 CastleRules active_rules;
 CardEntry cards[MAX_CARDS];
} Snapshot;
struct CastleEngine {Snapshot *s;CastleCommit commit;void *context;int migrated;};
static EventRules *event_rules(Snapshot*s,uint32_t event){
 for(unsigned i=0;i<MAX_EVENTS;i++)if(s->events[i].event==event)return &s->events[i];
 return NULL;
}
static void initialize_rules(Snapshot*s){
 unsigned n=0;
 for(size_t i=0;i<COUNT(castle_plans);i++){
  uint32_t event=castle_plans[i].event;if(event_rules(s,event))continue;
  if(n==MAX_EVENTS)abort();
  s->events[n++]=(EventRules){event,1,0,castle_rules_default()};
 }
 s->active_rules=castle_rules_default();
}
static const CastleQuest *lookup(uint32_t key){
 for(size_t i=0;i<COUNT(castle_quests);i++)if(castle_quests[i].key==key)return &castle_quests[i];
 return NULL;
}
static int equal(CastleCard a,CastleCard b){return a.id==b.id&&a.attribute==b.attribute;}
static CardEntry *card(Snapshot*s,uint32_t plan,CastleCard c,int create){
 for(uint32_t i=0;i<s->card_count;i++)if(s->cards[i].plan==plan&&s->cards[i].id==c.id&&s->cards[i].attribute==c.attribute)return &s->cards[i];
 if(!create||s->card_count==MAX_CARDS)return NULL;
 CardEntry *e=&s->cards[s->card_count++];*e=(CardEntry){plan,c.id,c.attribute,0,0};return e;
}
static Snapshot *copy(CastleEngine *e){Snapshot *s=malloc(sizeof(*s));if(s)memcpy(s,e->s,sizeof(*s));return s;}
static int commit(CastleEngine *e,Snapshot *s){
 if(!s)return CASTLE_STORAGE;
 size_t length=offsetof(Snapshot,cards)+s->card_count*sizeof(CardEntry);
 if(e->commit(s,length,e->context)){free(s);return CASTLE_STORAGE;}
 free(e->s);e->s=s;e->migrated=0;return CASTLE_OK;
}
CastleEngine *castle_create(const void *saved,size_t size,CastleCommit sink,void *ctx){
 if(!sink)return NULL;
 CastleEngine*e=calloc(1,sizeof(*e));if(!e)return NULL;
 e->s=calloc(1,sizeof(*e->s));e->commit=sink;e->context=ctx;
 if(!e->s){free(e);return NULL;}
 Snapshot*s=e->s;
 if(saved){
  const size_t old_header=offsetof(Snapshot,result);
  if(size<old_header||size>sizeof(*s))goto invalid;
  memcpy(s,saved,old_header);
  if(s->magic!=0x4353544c||s->card_count>MAX_CARDS)goto invalid;
  if(s->version==2){
   if(size!=old_header+s->card_count*sizeof(CardEntry))goto invalid;
   memcpy(s->cards,(const char*)saved+old_header,s->card_count*sizeof(CardEntry));
   s->version=4;e->migrated=1; // Unknown historical trophies stay unknown.
  }else if(s->version==3){
   if(size!=offsetof(SnapshotV3,cards)+s->card_count*sizeof(CardEntry))goto invalid;
   memcpy(s,saved,offsetof(SnapshotV3,cards));
   memcpy(s->cards,(const char*)saved+offsetof(SnapshotV3,cards),s->card_count*sizeof(CardEntry));
   s->version=4;e->migrated=1;
  }else if(s->version==4){
   if(size!=offsetof(Snapshot,cards)+s->card_count*sizeof(CardEntry))goto invalid;
   memcpy(s,saved,size);
  }else goto invalid;
  for(size_t i=0;i<COUNT(castle_quests);i++){
   CastleScore *v=&s->scores[i];
   if(v->trophies>7||v->rank>4||!isfinite(v->best_seconds)||v->best_seconds<0)goto invalid;
  }
  if(s->result.valid>1||(s->result.valid&&(!lookup(s->result.quest)||s->result.rank<1||s->result.rank>4||s->result.trophies>7||!isfinite(s->result.seconds)||s->result.seconds<0)))goto invalid;
  if(s->active>1||s->party_count>3)goto invalid;
  for(size_t i=0;i<COUNT(castle_plans);i++){
   const CastleQuest*q=lookup(s->current[i]);if(s->current[i]&&(!q||q->plan!=i))goto invalid;
  }
  for(uint32_t i=0;i<s->card_count;i++){
   CardEntry*c=&s->cards[i];if(c->plan>=COUNT(castle_plans)||!c->id||c->used>2||c->dead>1)goto invalid;
  }
  if(s->active){
   const CastleQuest*q=lookup(s->quest);
   if(!q||!s->request||!s->party_count||s->current[q->plan]!=s->quest)goto invalid;
   for(uint32_t i=0;i<s->party_count;i++){
    CardEntry*c=card(s,q->plan,s->party[i],0);if(!c||!c->used)goto invalid;
   }
  }
  if(e->migrated){
   initialize_rules(s);
   for(size_t i=0;i<COUNT(castle_plans);i++)if(s->current[i]!=castle_plans[i].first)
    event_rules(s,castle_plans[i].event)->attempted=1;
   for(unsigned i=0;i<s->card_count;i++)event_rules(s,castle_plans[s->cards[i].plan].event)->attempted=1;
   for(size_t i=0;i<COUNT(castle_quests);i++){
    CastleScore*v=&s->scores[i];if(v->clears||v->rank||v->trophies||v->best_seconds)
     event_rules(s,castle_plans[castle_quests[i].plan].event)->attempted=1;
   }
  }
 }else{
  s->magic=0x4353544c;s->version=4;initialize_rules(s);
  for(size_t i=0;i<COUNT(castle_plans);i++)s->current[i]=castle_plans[i].first;
 }
 for(unsigned i=0;i<MAX_EVENTS;i++){
  EventRules*r=&s->events[i];int known=0;
  for(size_t j=0;j<COUNT(castle_plans);j++)if(castle_plans[j].event==r->event)known=1;
  if(!known||!r->run_id||r->attempted>1||!castle_rules_valid(&r->rules))goto invalid;
  for(unsigned j=0;j<i;j++)if(s->events[j].event==r->event)goto invalid;
 }
 if(!castle_rules_valid(&s->active_rules))goto invalid;
 if(s->active){
  const CastleQuest*q=lookup(s->quest);EventRules*r=event_rules(s,castle_plans[q->plan].event);
  if(!r->attempted||memcmp(&r->rules,&s->active_rules,sizeof(CastleRules)))goto invalid;
 }
 return e;
invalid:castle_destroy(e);return NULL;
}
void castle_destroy(CastleEngine*e){if(e){free(e->s);free(e);}}
int castle_test_prepare(CastleEngine*e,uint32_t event,uint32_t key,int completed){
 const CastleQuest*q=lookup(key);
 if(!q||castle_plans[q->plan].event!=event||completed<0||completed>1)return CASTLE_BAD_QUEST;
 if(e->s->active)return CASTLE_BUSY;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 s->result=(CastleResult){0};unsigned kept=0;
 // Synthetic progress is a started run; it never silently unlocks real rules.
 unsigned first_plan=0;
 while(first_plan<COUNT(castle_plans)&&castle_plans[first_plan].event!=event)first_plan++;
 event_rules(s,event)->attempted=completed||key!=castle_plans[q->plan].first||q->plan!=first_plan;
 for(unsigned i=0;i<s->card_count;i++)if(castle_plans[s->cards[i].plan].event!=event)s->cards[kept++]=s->cards[i];
 s->card_count=kept;
 for(size_t i=0;i<COUNT(castle_plans);i++)if(castle_plans[i].event==event)
  s->current[i]=(completed||i<q->plan)?0:i==q->plan?key:castle_plans[i].first;
 for(size_t i=0;i<COUNT(castle_quests);i++)if(castle_plans[castle_quests[i].plan].event==event){
  const CastleQuest*t=&castle_quests[i];s->scores[i]=(CastleScore){0};
  if(completed||t->plan<q->plan||(t->plan==q->plan&&t->first_floor<q->first_floor))
   s->scores[i]=(CastleScore){0,4,1,0}; // Synthetic clear, never awards trophies.
 }
 return commit(e,s);
}
uint32_t castle_current(CastleEngine*e,uint32_t event,uint32_t key){
 const CastleQuest*q=lookup(key);return q&&castle_plans[q->plan].event==event?e->s->current[q->plan]:0;
}
uint32_t castle_frontier(CastleEngine*e,uint32_t event){
 for(size_t i=0;i<COUNT(castle_plans);i++)
  if(castle_plans[i].event==event&&e->s->current[i])return e->s->current[i];
 return 0;
}
static int section_cleared(CastleEngine*e,size_t plan){
 if(!e->s->current[plan])return 1;
 for(size_t j=0;j<COUNT(castle_quests);j++)
  if(castle_quests[j].plan==plan&&!castle_quests[j].next)
   return e->s->scores[j].clears!=0;
 return 0;
}
uint32_t castle_cleared_floor(CastleEngine*e,uint32_t event){
 uint32_t highest=0;
 for(size_t i=0;i<COUNT(castle_plans);i++)if(castle_plans[i].event==event){
  if(!section_cleared(e,i))return lookup(e->s->current[i])->first_floor-1;
  for(size_t j=0;j<COUNT(castle_quests);j++)
   if(castle_quests[j].plan==i&&!castle_quests[j].next)highest=castle_quests[j].last_floor;
 }
 return highest;
}
int castle_unlocked(CastleEngine*e,uint32_t event,uint32_t key){
 const CastleQuest*q=lookup(key);
 if(!q||castle_plans[q->plan].event!=event)return 0;
 for(size_t i=0;i<q->plan;i++)if(castle_plans[i].event==event&&!section_cleared(e,i))return 0;
 return 1;
}
int castle_started(CastleEngine*e,uint32_t key){
 const CastleQuest*q=lookup(key);if(!q)return 0;
 if(e->s->current[q->plan]!=castle_plans[q->plan].first)return 1;
 for(uint32_t i=0;i<e->s->card_count;i++)if(e->s->cards[i].plan==q->plan)return 1;
 return 0;
}
uint32_t castle_resume_quest(CastleEngine*e,uint32_t event){
 uint32_t next=castle_frontier(e,event);
 // Unlocking the next section does not mean the player has entered it.
 return next&&castle_started(e,next)?next:0;
}
uint32_t castle_resume_entry(CastleEngine*e,uint32_t event,uint32_t selected){
 const CastleQuest *entry=lookup(selected);
 uint32_t next=castle_resume_quest(e,event);
 const CastleQuest *resume=lookup(next);
 return entry&&resume&&entry->plan==resume->plan&&castle_plans[entry->plan].event==event?next:0;
}
CastleCardStatus castle_card_status(CastleEngine*e,uint32_t key,CastleCard c){
 const CastleQuest*q=lookup(key);
 if(q&&castle_rules(e,castle_plans[q->plan].event).card_use==CASTLE_USE_TOWER){
  CastleCardStatus sum={0};
  for(unsigned i=0;i<e->s->card_count;i++){
   CardEntry*x=&e->s->cards[i];
   if(x->id==c.id&&x->attribute==c.attribute&&castle_plans[x->plan].event==castle_plans[q->plan].event){sum.used+=x->used;sum.dead|=x->dead;}
  }
  return sum;
 }
 CardEntry*x=q?card(e->s,q->plan,c,0):NULL;
 return x?(CastleCardStatus){x->used,x->dead}:(CastleCardStatus){0,0};
}
int castle_begin_checked(CastleEngine*e,uint32_t event,uint32_t key,const CastleCard*party,const CastleCardFacts*facts,uint32_t count,uint32_t request,uint32_t*reason){
 if(reason)*reason=0;
 const CastleQuest*q=lookup(key);
 if(!q||castle_plans[q->plan].event!=event||e->s->current[q->plan]!=key)return CASTLE_BAD_QUEST;
 if(!castle_unlocked(e,event,key))return CASTLE_BAD_QUEST;
 if(!party||!count||count>3||!request)return CASTLE_BAD_PARTY;
 if(e->s->active){
  if(e->s->request==request&&e->s->quest==key&&e->s->party_count==count&&!memcmp(e->s->party,party,count*sizeof(*party)))return CASTLE_OK;
  return CASTLE_BUSY;
 }
 if(request<=e->s->last_request)return CASTLE_STALE;
 CastleRules rules=castle_rules(e,event);
 if(rules.max_party&&count>rules.max_party){if(reason)*reason=CASTLE_DENY_COUNT;return CASTLE_TAG_BLOCKED;}
 for(uint32_t i=0;i<count;i++){
  if(!party[i].id)return CASTLE_BAD_PARTY;
  for(uint32_t j=0;j<i;j++)if(equal(party[i],party[j]))return CASTLE_BAD_PARTY;
  uint32_t why=castle_rules_card(&rules,facts?facts+i:NULL);
  if(why){if(reason)*reason=why;return CASTLE_TAG_BLOCKED;}
  CastleCardStatus c=castle_card_status(e,key,party[i]);if(c.dead||c.used>=castle_card_limit(e,event))return CASTLE_CARD_BLOCKED;
 }
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 for(uint32_t i=0;i<count;i++){
  CardEntry*c=card(s,q->plan,party[i],1);if(!c){free(s);return CASTLE_STORAGE;}c->used++;
 }
 s->active=1;s->request=request;s->quest=key;s->party_count=count;
 event_rules(s,event)->attempted=1;s->active_rules=rules;
 s->result.valid=0;
 memcpy(s->party,party,count*sizeof(*party));return commit(e,s);
}
int castle_begin(CastleEngine*e,uint32_t event,uint32_t key,const CastleCard*party,uint32_t count,uint32_t request){
 return castle_begin_checked(e,event,key,party,NULL,count,request,NULL);
}
int castle_dead(CastleEngine*e,uint32_t request,CastleCard c){
 if(!e->s->active||e->s->request!=request)return CASTLE_STALE;
 int member=0;for(uint32_t i=0;i<e->s->party_count;i++)if(equal(c,e->s->party[i]))member=1;
 if(!member)return CASTLE_BAD_PARTY;
 const CastleQuest*q=lookup(e->s->quest);CardEntry*x=card(e->s,q->plan,c,0);
 if(x->dead)return CASTLE_OK;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 card(s,q->plan,c,0)->dead=1;return commit(e,s);
}
static const CastleScoring *scoring(uint32_t key){
 for(size_t i=0;i<COUNT(castle_scoring);i++)if(castle_scoring[i].key==key)return &castle_scoring[i];
 return NULL;
}
unsigned castle_rank(uint32_t key,float seconds){
 const CastleScoring *s=scoring(key);if(!s||!isfinite(seconds)||seconds<0)return 0;
 for(unsigned i=0;i<3;i++)if(seconds<(float)s->cutoffs[i])return i+1;
 return 4;
}
CastleScore castle_score(CastleEngine*e,uint32_t key){
 const CastleQuest *q=lookup(key);return q?e->s->scores[q-castle_quests]:(CastleScore){0};
}
CastleResult castle_result(CastleEngine*e){return e->s->result;}
static int finish(CastleEngine*e,uint32_t request,uint32_t outcome,float seconds,uint32_t deaths,int scored){
 if(!request||outcome>CASTLE_INTERRUPTED)return CASTLE_STALE;
 if(!e->s->active)return e->s->last_request==request&&e->s->last_outcome==outcome?CASTLE_OK:CASTLE_STALE;
 if(e->s->request!=request)return CASTLE_STALE;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 s->result.valid=0;
 if(outcome==CASTLE_CLEAR){
  const CastleQuest*q=lookup(s->quest);s->current[q->plan]=q->next;
  if(scored){
   unsigned rank=castle_rank(s->quest,seconds),mask=0;
   if(!rank){free(s);return CASTLE_BAD_SAVE;}
   for(unsigned i=0;i<s->party_count;i++){
    CardEntry *c=card(s,q->plan,s->party[i],0);if(c&&c->dead)deaths=1;
   }
   const CastleScoring *rules=scoring(s->quest);
   for(unsigned i=0;i<3;i++)if((rules->kind[i]==1&&rank<=rules->limit[i])||(rules->kind[i]==4&&!deaths))mask|=1u<<i;
   CastleScore *v=&s->scores[q-castle_quests];v->trophies|=mask;
   if(!v->rank||rank<v->rank)v->rank=rank;
   if(!v->clears||seconds<v->best_seconds)v->best_seconds=seconds;
   if(v->clears<UINT32_MAX)v->clears++;
   s->result=(CastleResult){s->quest,rank,mask,1,seconds};
  }
 }
 s->active=0;s->last_request=request;s->last_outcome=outcome;return commit(e,s);
}
int castle_finish(CastleEngine*e,uint32_t request,uint32_t outcome){return finish(e,request,outcome,0,0,0);}
int castle_finish_scored(CastleEngine*e,uint32_t request,uint32_t outcome,float seconds,uint32_t deaths){return finish(e,request,outcome,seconds,deaths,1);}
int castle_reset(CastleEngine*e,uint32_t event,uint32_t key){
 if(e->s->active)return CASTLE_BUSY;
 const CastleQuest*q=lookup(key);if(!q||castle_plans[q->plan].event!=event)return CASTLE_BAD_QUEST;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 s->current[q->plan]=castle_plans[q->plan].first;
 uint32_t count=0;for(uint32_t i=0;i<s->card_count;i++)if(s->cards[i].plan!=q->plan||event_rules(s,event)->rules.card_use==CASTLE_USE_TOWER)s->cards[count++]=s->cards[i];
 s->card_count=count;return commit(e,s);
}
int castle_recover(CastleEngine*e){return e->s->active?castle_finish(e,e->s->request,CASTLE_INTERRUPTED):e->migrated?commit(e,copy(e)):CASTLE_OK;}
uint32_t castle_next_request(CastleEngine*e){return (e->s->active?e->s->request:e->s->last_request)+1;}
int castle_reset_all(CastleEngine*e,uint32_t event){
 if(e->s->active)return CASTLE_BUSY;
 int found=0;
 for(size_t i=0;i<COUNT(castle_plans);i++)if(castle_plans[i].event==event)found=1;
 if(!found)return CASTLE_BAD_QUEST;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 EventRules*r=event_rules(s,event);if(r->run_id==UINT32_MAX){free(s);return CASTLE_BAD_SAVE;}r->run_id++;r->attempted=0;
 for(size_t i=0;i<COUNT(castle_plans);i++)if(castle_plans[i].event==event)s->current[i]=castle_plans[i].first;
 uint32_t count=0;
 for(uint32_t i=0;i<s->card_count;i++)if(castle_plans[s->cards[i].plan].event!=event)s->cards[count++]=s->cards[i];
 s->card_count=count;
 s->result.valid=0;
 for(size_t i=0;i<COUNT(castle_quests);i++)if(castle_plans[castle_quests[i].plan].event==event)memset(&s->scores[i],0,sizeof(CastleScore));
 return commit(e,s);
}
CastleRules castle_rules(CastleEngine*e,uint32_t event){
 EventRules*r=event_rules(e->s,event);return r?r->rules:castle_rules_default();
}
CastleRules castle_active_rules(CastleEngine*e){return e->s->active?e->s->active_rules:castle_rules_default();}
uint32_t castle_run_id(CastleEngine*e,uint32_t event){EventRules*r=event_rules(e->s,event);return r?r->run_id:0;}
unsigned castle_card_limit(CastleEngine*e,uint32_t event){return castle_rules(e,event).card_use?1:2;}
int castle_can_change_rules(CastleEngine*e,uint32_t event){
 EventRules*r=event_rules(e->s,event);return r&&!e->s->active&&!r->attempted;
}
int castle_set_rules(CastleEngine*e,uint32_t event,const CastleRules*r){
 if(!event_rules(e->s,event))return CASTLE_BAD_QUEST;
 if(!castle_rules_valid(r))return CASTLE_BAD_RULES;
 if(!castle_can_change_rules(e,event))return CASTLE_RULES_FROZEN;
 Snapshot*s=copy(e);if(!s)return CASTLE_STORAGE;
 event_rules(s,event)->rules=*r;return commit(e,s);
}
