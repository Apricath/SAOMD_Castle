#include <assert.h>
#include <stdio.h>
#include "battle/player_position.h"
int main(int argc,char **argv){
 unsigned char p[4096]={0},before[4096];
 for(unsigned width=4;width<=8;width+=4){
  unsigned pos=width==4?0x54:0x80,vis=width==4?0x3d:0x55;
  float x=1510.729f;memset(p,0,sizeof(p));memcpy(p+pos,&x,4);
  p[vis]=p[vis+1]=1;memcpy(before,p,sizeof(p));
  assert(castle_player_x(p,100,width)==x);
  assert(!memcmp(p,before,sizeof(p)));
  assert(castle_player_x(p,0,width)==-1);
  p[vis+1]=0;assert(castle_player_x(p,100,width)==-1);
  p[vis+1]=1;p[vis]=0;assert(castle_player_x(p,100,width)==-1);
 }
 if(argc>1){
  FILE*f=fopen(argv[1],"rb");assert(f);size_t n=fread(p,1,sizeof(p),f);fclose(f);assert(n>0x84);
  memcpy(before,p,sizeof(p));float x=castle_player_x(p,100,8);
  assert(x>1510&&x<1511);assert(!memcmp(p,before,sizeof(p)));
  printf("Captured BattlePlayer x=%f; read-only PASS\n",x);
 }
 puts("ARM32/ARM64 coordinate, visibility, HP checks PASS");return 0;
}
