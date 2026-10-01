#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "castle/rules.h"
#define A_UINT_GET 0
#include "castle/tag_facts.h"
static uint32_t integer(const void *p){uint32_t x;memcpy(&x,p,4);return x;}
int main(void){
 unsigned char ch[0x820]={0},blob[512]={0};unsigned char *table=blob+128;
 uint16_t vsize=120,tsize=64;int32_t delta=128;
 memcpy(blob,&vsize,2);memcpy(blob+2,&tsize,2);memcpy(table,&delta,4);
 const unsigned fields[]={0,1,3,9,53},values[]={15007,5,6,2,1001};
 for(unsigned i=0;i<5;i++){uint16_t at=4+i*4;memcpy(blob+4+2*fields[i],&at,2);memcpy(table+at,&values[i],4);}
 memcpy(ch+TAG_MASTER_PTR,&table,sizeof(table));memcpy(ch+TAG_MASTER_ID,values,4);
 uint32_t skills[]={10,2};uintptr_t start=(uintptr_t)skills,end=start+sizeof(skills);
 memcpy(ch+TAG_ABILITIES,&start,sizeof(start));memcpy(ch+TAG_ABILITIES+sizeof(void*),&end,sizeof(end));
 CastleCardFacts f=tag_character((uintptr_t)integer,ch);
 assert(f.known==31&&f.rarity==5&&f.job==6&&f.element==2&&f.person_mask[0]==1);
 assert(f.ability_mask==((1u<<10)|(1u<<2)));
 skills[0]=0;f=tag_character((uintptr_t)integer,ch);assert((f.known&CASTLE_FACT_ABILITY)&&f.ability_mask==(1u<<2));
 uint32_t id=1116;memcpy(table+20,&id,4);
 f=tag_character((uintptr_t)integer,ch);assert(!(f.known&CASTLE_FACT_PERSON));
 for(unsigned i=0;i<sizeof(castle_person_categories)/sizeof(castle_person_categories[0]);i++)if(castle_person_categories[i].index==28){
  memcpy(table+20,&castle_person_categories[i].id,4);break;
 }
 f=tag_character((uintptr_t)integer,ch);assert((f.known&CASTLE_FACT_PERSON)&&f.person_mask[0]==(1u<<28));
 skills[0]=99;f=tag_character((uintptr_t)integer,ch);assert(!(f.known&CASTLE_FACT_ABILITY));
 memset(ch+TAG_MASTER_ID,0,4);f=tag_character((uintptr_t)integer,ch);assert(!f.known);
 puts("PASS: native master identity, current rarity, Gun, Other, unknown person and Ability vector");
 return 0;
}
