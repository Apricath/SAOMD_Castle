// Host simulation of the verified 64-bit ABI boundaries. No game/emulator runs.
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "castle/state.h"
#include <contract.h>
static CastleEngine *engine;
static int state_error;
static uintptr_t gamebase;
#define LOG(...) ((void)0)
#define _SC_PAGESIZE 0
#define PROT_READ 1
#define PROT_WRITE 2
static long sysconf(int n){(void)n;return 4096;}
static int mprotect(void*p,size_t n,int m){(void)p;(void)n;(void)m;return 0;}
static void ensure_state(void){}
static void *hook_function(uintptr_t a,void*b,const unsigned char*c,unsigned d){(void)a;(void)b;(void)c;(void)d;return NULL;}
#include "castle/progress_bridge.h"
static unsigned char model[0x60],flags[3];
static void *getter(void *api,unsigned key,unsigned difficulty){(void)api;(void)difficulty;memcpy(model,&key,4);return model;}
static unsigned char *subscript(void *map,void *key){assert(map==model+0x20);unsigned i=*(unsigned char*)key;assert(i>=1&&i<=3);return flags+i-1;}
static int sink(const void*p,size_t n,void*ctx){(void)p;(void)n;(void)ctx;return 0;}
static unsigned callbacks;
static void callback(void*a,void*b,void*c,void*d){(void)a;(void)b;(void)c;(void)d;callbacks++;}
static void clear(unsigned key,unsigned request,float seconds){
 CastleCard party={request+1000,1};
 assert(!castle_begin(engine,485101,key,&party,1,request));
 assert(!castle_finish_scored(engine,request,CASTLE_CLEAR,seconds,0));
}
int main(void){
 assert(sizeof(void*)==8);
 engine=castle_create(NULL,0,sink,NULL);assert(engine);
 quest_level_original=getter;quest_result_original=callback;
 gamebase=(uintptr_t)subscript-0xd416f8;
 model[4]=1;
 castle_quest_level(NULL,4851001,1);assert(model[5]==1&&!flags[0]&&!flags[1]&&!flags[2]);
 castle_quest_level(NULL,4851010,1);assert(model[5]==0);
 clear(4851001,1,150.0f);
 castle_quest_level(NULL,4851001,1);
 assert(model[0x19]==2&&*(uint32_t*)(model+0xc)==1);
 assert(!flags[0]&&flags[1]&&flags[2]);
 unsigned char result[0x330]={0},nodes[3][48]={{0}};
 *(unsigned*)(result+0x68)=4851001;result[0x78]=1;
 uintptr_t *map=(uintptr_t*)(result+0x90),*sentinel=map+1;
 map[0]=(uintptr_t)nodes[0];map[1]=(uintptr_t)nodes[1];map[2]=3;
 for(unsigned i=0;i<3;i++){
  uintptr_t *n=(uintptr_t*)nodes[i];n[2]=(uintptr_t)(i==1?sentinel:(uintptr_t*)nodes[1]);
  nodes[i][28]=i+1;nodes[i][32]=9;*(unsigned*)(nodes[i]+36)=100+i;
 }
 ((uintptr_t*)nodes[1])[0]=(uintptr_t)nodes[0];((uintptr_t*)nodes[1])[1]=(uintptr_t)nodes[2];
 void *ptr=result;unsigned char ok=1;
 castle_quest_result(NULL,&ptr,&ok,NULL);assert(callbacks==1);
 assert(result[0x78]==2&&*(float*)(result+0x70)==150.0f);
 assert(nodes[0][32]==0&&nodes[1][32]==1&&nodes[2][32]==1);
 for(unsigned i=0;i<3;i++)assert(*(unsigned*)(nodes[i]+36)==100+i);
 // Error callbacks and unrelated quests pass through without mutation.
 result[0x78]=4;ok=0;castle_quest_result(NULL,&ptr,&ok,NULL);assert(result[0x78]==4);
 ok=1;*(unsigned*)(result+0x68)=1001001;castle_quest_result(NULL,&ptr,&ok,NULL);assert(result[0x78]==4);
 castle_quest_result(NULL,NULL,&ok,NULL);assert(callbacks==4);
 for(unsigned key=4851002;key<=4851009;key++)clear(key,key-4851000,10);
 castle_quest_level(NULL,4851010,1);assert(model[5]==1);
 castle_quest_level(NULL,4851019,1);assert(model[5]==0);
 state_error=1;castle_quest_level(NULL,4851001,1);assert(model[5]==0);state_error=0;
 // Other modes/difficulties retain their native data.
 memset(model,0x55,sizeof(model));model[4]=2;
 castle_quest_level(NULL,4851001,2);assert(model[5]==0x55&&model[0x19]==0x55);
 castle_quest_level(NULL,1001001,1);assert(model[5]==0x55);
 castle_destroy(engine);
 puts("PASS: list projection, lock/unlock, result ABI, trophy tree and callback pass-through");
}
