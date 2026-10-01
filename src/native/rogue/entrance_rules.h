#ifndef SLAY_ENTRANCE_RULES_H
#define SLAY_ENTRANCE_RULES_H
#include "rogue.h"
static int slay_entrance_unlocked(unsigned frontier,unsigned key){
 if(!slay_key(frontier)||!slay_key(key))return 0;
 return key==frontier||((key-SLAY_FIRST)%5==4&&(key-SLAY_FIRST)/5==(frontier-SLAY_FIRST)/5);
}
#endif
