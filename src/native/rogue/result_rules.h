#ifndef SLAY_RESULT_RULES_H
#define SLAY_RESULT_RULES_H
#include <math.h>
/* Same strict cutoffs as Slay's native quest_level rows, in seconds. */
static CastleResult slay_result_scored(unsigned quest,float seconds,unsigned deaths){
 CastleResult r={0};
 if(!slay_key(quest)||!isfinite(seconds)||seconds<0)return r;
 unsigned rank=seconds<1800?1:seconds<2400?2:seconds<3600?3:4;
 r=(CastleResult){quest,rank,(rank==1?1u:0u)|(rank<=2?2u:0u)|(!deaths?4u:0u),1,seconds};
 return r;
}
#endif
