#include "scout/scout.h"
#include "scout_catalog.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {unsigned phase,roll,index,calls;} Fixed;
static int fixed(void*p,uint32_t*out){Fixed*f=p;*out=f->phase++%2?f->index+3200:f->roll+100;f->calls++;return 0;}
static int broken(void*p,uint32_t*out){(void)p;(void)out;return -1;}
static int mixed(void*p,uint32_t*out){
 unsigned*call=p;unsigned draw=*call/2;
 // Deliberately low/high/middle order, repeated cards within each tier.
 static const unsigned roll[]={75,0,10};
 *out=((*call)++%2)?3200:100+roll[draw%3];return 0;
}
static uint32_t random_state=1234567;
static int random_word(void*p,uint32_t*out){(void)p;random_state^=random_state<<13;random_state^=random_state>>17;random_state^=random_state<<5;*out=random_state;return 0;}
int main(int argc,char**argv){
 assert(argc==2);const char*path=argv[1];remove(path);
 unsigned tiers[5]={0},hits[SCOUT_COUNT]={0};
 for(unsigned roll=0;roll<100;roll++){Fixed f={0,roll,0,0};unsigned k;assert(!scout_pick(scout_cards,fixed,&f,&k));tiers[scout_cards[k].rarity]++;}
 assert(tiers[4]==4&&tiers[3]==21&&tiers[2]==75);
 memset(tiers,0,sizeof(tiers));
 for(unsigned i=0;i<1000000;i++){unsigned k;assert(!scout_pick(scout_cards,random_word,NULL,&k));tiers[scout_cards[k].rarity]++;hits[k]++;}
 assert(tiers[4]>39000&&tiers[4]<41000&&tiers[3]>208000&&tiers[3]<212000);
 for(unsigned i=0;i<SCOUT_COUNT;i++)assert(hits[i]>0);
 ScoutState s={0},loaded={0};assert(scout_load(path,&s)==0);
 Fixed f={0,0,0,0};assert(!scout_draw(path,&s,scout_cards,1,11,fixed,&f));
 assert(!s.results[0].owned&&s.results[1].owned&&s.crystals==500);
 assert(scout_load(path,&loaded)==1&&!memcmp(&s,&loaded,sizeof(s)));
 unsigned calls=f.calls;assert(scout_draw(path,&s,scout_cards,1,11,fixed,&f)==1&&f.calls==calls);
 assert(scout_draw(path,&s,scout_cards,1,1,fixed,&f)==-1);
 ScoutState before=s;
 assert(scout_draw(path,&s,scout_cards,2,10,fixed,&f)==-1);
 assert(scout_draw(path,&s,scout_cards,3,1,fixed,&f)==-1);
 assert(scout_draw(path,&s,scout_cards,2,1,broken,NULL)==-1);
 assert(scout_draw("missing-directory/scout.bin",&s,scout_cards,2,1,fixed,&f)==-1);
 assert(!memcmp(&s,&before,sizeof(s)));
 assert(!scout_draw(path,&s,scout_cards,2,1,fixed,&f)&&s.crystals==550);
 unsigned call=0;assert(!scout_draw(path,&s,scout_cards,3,11,mixed,&call));
 const unsigned expected[]={2,4,3};
 for(unsigned i=0;i<s.count;i++)assert(s.results[i].rarity==expected[i%3]);
 for(unsigned i=0;i<s.count;i++)for(unsigned j=i+1;j<s.count;j++)
  if(s.results[i].id==s.results[j].id)assert(s.results[j].owned);
 assert(scout_load(path,&loaded)==1&&!memcmp(&s,&loaded,sizeof(s)));
 calls=call;assert(scout_draw(path,&s,scout_cards,3,11,mixed,&call)==1&&call==calls);
 FILE*file=fopen(path,"r+b");assert(file);fputc('X',file);fclose(file);
 assert(scout_load(path,&loaded)==-1);remove(path);
 puts("Scout PASS: exact tier partitions, million-draw distribution, all 59 cards, same-batch duplicates, replay, reload, corrupt data and failed-save rollback.");
 return 0;
}
