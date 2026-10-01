#ifndef SLAY_ENCOUNTER_RULES_H
#define SLAY_ENCOUNTER_RULES_H
/* The save keeps its original 0..3 roll and element. Hash the seed/floor to
 * expand that roll into the admitted pool without changing the V1 layout. */
static const SlayEncounter*slay_encounter_for(const SlayState*s,unsigned floor){
 const SlayFloor*f=s->floors+floor;
 uint32_t x=s->seed^(0x9e3779b9u*(floor+1))^(f->enemy*0x85ebca6bu);
 x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;
 unsigned count=0;
 for(unsigned i=0;i<SLAY_ENCOUNTER_COUNT;i++)if(slay_encounters[i].boss==floor%2&&slay_encounters[i].element==f->element)count++;
 if(!count)return NULL;
 unsigned pick=x%count;
 for(unsigned i=0;i<SLAY_ENCOUNTER_COUNT;i++)if(slay_encounters[i].boss==floor%2&&slay_encounters[i].element==f->element){if(!pick--)return slay_encounters+i;}
 return NULL;
}
#endif
