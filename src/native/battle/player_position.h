#ifndef CASTLE_PLAYER_POSITION_H
#define CASTLE_PLAYER_POSITION_H
#include <string.h>
// BattleObject::update uses these BattlePlayer fields in the original client.
// They are not cocos2d Node properties or virtual functions.
static float castle_player_x(const unsigned char *player,int hp,unsigned pointer_size){
 unsigned position=pointer_size==4?0x54:0x80;
 unsigned visible=pointer_size==4?0x3d:0x55;
 if(hp<=0||!player[visible]||!player[visible+1])return -1.0f;
 float x;memcpy(&x,player+position,sizeof(x));
 return x>=0.0f&&x<100000.0f?x:-1.0f;
}
#endif
