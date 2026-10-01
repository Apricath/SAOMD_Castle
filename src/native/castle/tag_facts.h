// UserCharacter and native Sort/Filter, verified in both pristine ABIs.
#include <tag_catalog.h>
#if defined(__arm__)
#define TAG_MASTER_PTR 4
#define TAG_MASTER_ID 0xc
#define TAG_ABILITIES 0x4b0
#else
#define TAG_MASTER_PTR 8
#define TAG_MASTER_ID 0x18
#define TAG_ABILITIES 0x7d0
#endif
static uint32_t tag_field(const unsigned char *table,unsigned field,int byte){
 int32_t delta;memcpy(&delta,table,4);const unsigned char *vt=table-delta;
 uint16_t size,offset;memcpy(&size,vt,2);
 if(size<4||size>512||4+field*2+2>size)return 0;
 memcpy(&offset,vt+4+field*2,2);if(!offset)return 0;
 uint32_t value=0;memcpy(&value,table+offset,byte?1:4);return value;
}
static CastleCardFacts tag_character(uintptr_t base,const void *character){
 CastleCardFacts f={0};if(!character)return f;
 const char *ch=character;
 const unsigned char *master=*(const unsigned char*const*)(ch+TAG_MASTER_PTR);
 if(!master)return f;
 f.master_id=((uint32_t(*)(const void*))(base+A_UINT_GET))(ch+TAG_MASTER_ID);
 if(!f.master_id||tag_field(master,0,0)!=f.master_id)return f;
 f.job=tag_field(master,3,1);f.element=tag_field(master,9,1);f.rarity=tag_field(master,1,1);
 if(f.job>=1&&f.job<=11)f.known|=CASTLE_FACT_JOB;
 if(f.element>=1&&f.element<=7)f.known|=CASTLE_FACT_ELEMENT;
 if(f.rarity>=1&&f.rarity<=6)f.known|=CASTLE_FACT_RARITY;
 uint32_t person=tag_field(master,53,0);
 for(unsigned i=0;i<sizeof(castle_person_categories)/sizeof(castle_person_categories[0]);i++){
  const CastlePersonCategory*p=&castle_person_categories[i];
  if(p->id==person){f.known|=CASTLE_FACT_PERSON;f.person_mask[p->index/32]|=1u<<(p->index%32);break;}
 }
 uintptr_t begin=*(const uintptr_t*)(ch+TAG_ABILITIES),end=*(const uintptr_t*)(ch+TAG_ABILITIES+sizeof(void*));
 if(end>=begin&&(end-begin)%4==0&&end-begin<=256&&(!end||begin)){
  f.known|=CASTLE_FACT_ABILITY;
  for(uintptr_t at=begin;at<end;at+=4){
   uint32_t id;memcpy(&id,(const void*)at,4);
   // Native builder 0x684ae4 appends zero for empty master tag slots.
   if(id>=1&&id<=CASTLE_ABILITY_COUNT)f.ability_mask|=1u<<id;
   else if(id)f.known&=~CASTLE_FACT_ABILITY;
  }
 }
 return f;
}
static const char *tag_reason(uint32_t reason){
 if(reason&CASTLE_DENY_UNKNOWN)return "Character classification unavailable.";
 if(reason&CASTLE_DENY_COUNT)return "Party exceeds this Castle's maximum size.";
 if(reason&CASTLE_DENY_PERSON)return "Character is outside the allowed person Filter.";
 if(reason&CASTLE_DENY_JOB)return "Character weapon class is not allowed.";
 if(reason&CASTLE_DENY_ELEMENT)return "Character attribute is not allowed.";
 if(reason&CASTLE_DENY_RARITY)return "Character current rarity is banned.";
 if(reason&CASTLE_DENY_ABILITY)return "Character has a banned Ability Filter tag.";
 return "Character is unavailable under this Castle's rules.";
}
