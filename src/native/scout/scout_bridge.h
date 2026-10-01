// Original-client ValueMap parsers own all returned models. Borrowed response
// maps are released only AFTER their synchronous parser callbacks return.
#include "scout.h"
#include "scout_catalog.h"
#include "scout_stills.h"
#if defined(__arm__)
#define S_NEW 0x462fc8
#define S_DELETE 0x462fec
#define S_SUBSCRIPT 0x5d26cd
#define S_VALUE_DESTROY 0xdfa835
#define S_LIST_PARSE 0xae2be1
#define S_DETAIL_PARSE 0xae270d
#define S_DRAW_PARSE 0xae0ed1
#define S_LOADING_START 0x6e7711
#define S_ITEMS_OFFSET 0x68
#define S_BALANCE_OFFSET 0x320
#define S_MASTER_ID 0xc
#else
#define S_NEW 0x97ad50
#define S_DELETE 0x97be00
#define S_SUBSCRIPT 0xb5dbfc
#define S_VALUE_DESTROY 0x180fa20
#define S_LIST_PARSE 0x1337ae4
#define S_DETAIL_PARSE 0x133735c
#define S_DRAW_PARSE 0x1334ef8
#define S_LOADING_START 0xd0dcd4
#define S_ITEMS_OFFSET 0xc8
#define S_BALANCE_OFFSET 0x620
#define S_MASTER_ID 0x18
#endif
typedef struct {uint64_t data;uint32_t type,pad;} ScoutValue;
_Static_assert(sizeof(ScoutValue)==16,"Native cocos2d::Value stride");
_Static_assert(sizeof(ScoutState)==200,"Scout save ABI must match on both targets");
typedef struct {void*begin,*end,*capacity;} ScoutVector;
static ScoutState scout_state;
static int scout_loaded,scout_status,scout_busy;
static char scout_path[256];
static pthread_mutex_t scout_mutex=PTHREAD_MUTEX_INITIALIZER;
static void*scout_alloc(size_t n){void*p=((void*(*)(size_t))(gamebase+S_NEW))(n);memset(p,0,n);return p;}
static void scout_delete(void*p){if(p)((void(*)(void*))(gamebase+S_DELETE))(p);}
static void scout_destroy(ScoutValue*v){((void(*)(void*))(gamebase+S_VALUE_DESTROY))(v);}
static void scout_string(void*p,const char*s){
#if defined(__arm__)
 ((void(*)(void*,const char*,size_t))(gamebase+0x59f199))(p,s,strlen(s));
#else
 ((void(*)(void*,const char*))(gamebase+0xb42c9c))(p,s);
#endif
}
static void*scout_map(ScoutValue*v){
 void*p=scout_alloc(5*sizeof(void*));float factor=1;memcpy((char*)p+4*sizeof(void*),&factor,4);
 v->data=(uintptr_t)p;v->type=11;return p;
}
static ScoutValue*scout_at(void*m,const char*k){
 uintptr_t s[3]={0};scout_string(s,k);
 ScoutValue*v=((ScoutValue*(*)(void*,void*))(gamebase+S_SUBSCRIPT))(m,s);
 if(*(unsigned char*)s&1)scout_delete((void*)s[2]);return v;
}
static void scout_num(void*m,const char*k,uint32_t x){ScoutValue*v=scout_at(m,k);scout_destroy(v);v->data=x;v->type=3;}
static void scout_text(void*m,const char*k,const char*s){ScoutValue*v=scout_at(m,k);scout_destroy(v);void*p=scout_alloc(3*sizeof(void*));scout_string(p,s);v->data=(uintptr_t)p;v->type=9;}
static void*scout_object(void*m,const char*k){return scout_map(scout_at(m,k));}
static ScoutValue*scout_array(void*m,const char*k,unsigned n){
 ScoutValue*v=scout_at(m,k);ScoutVector*a=scout_alloc(sizeof(*a));
 if(n){a->begin=scout_alloc(n*sizeof(ScoutValue));a->end=(ScoutValue*)a->begin+n;a->capacity=a->end;}
 v->data=(uintptr_t)a;v->type=10;return a->begin;
}
static void*scout_callback(void*f){return *(void**)((char*)f+O_CALLBACK);}
static void scout_parse(uintptr_t parser,void*driver,void*cb,void*map){
 uintptr_t bind[12]={0};bind[2]=(uintptr_t)driver;bind[8]=(uintptr_t)scout_callback(cb);
 // Active-list and draw parsers dispatch the original loading-end event.
 // Detail's original RealDriver/parser deliberately omit this event pair.
 if(parser!=S_DETAIL_PARSE)((void(*)(void))(gamebase+S_LOADING_START))();
 uint32_t status=1;((void(*)(void*,void*,void*,void*))(gamebase+parser))(bind,NULL,map,&status);
}
static void scout_load_state(void){
 if(scout_loaded)return;
 char package[80]={0};FILE*f=fopen("/proc/self/cmdline","r");if(f){fread(package,1,sizeof(package)-1,f);fclose(f);}
 snprintf(scout_path,sizeof(scout_path),"/data/data/%s/files/offline-scout-v1.bin",package);
 scout_status=scout_load(scout_path,&scout_state);scout_loaded=1;
 LOG("SCOUT state load=%d",scout_status);
}
static void*scout_api(void){return ((void*(*)(void))(gamebase+A_API))();}
static void scout_load_inventory(void){
 void*api=scout_api();uintptr_t*v=(uintptr_t*)((char*)api+O_CHARS);
#if defined(__arm__)
 const uintptr_t characters=0x76203d,items=0x761ef9;
#else
 const uintptr_t characters=0xdd9de4,items=0xdd9bdc;
#endif
 // Town does not eagerly fetch these caches. Use original GameApi callbacks
 // to load the offline inventory before deciding New/Owned or crystal totals.
  if(v[0]==v[1])((void(*)(void*))(gamebase+characters))(api);
  LOG("SCOUT inventory characters=%u",(unsigned)((v[1]-v[0])/sizeof(void*)));
 v=(uintptr_t*)((char*)api+S_ITEMS_OFFSET);
 if(v[0]==v[1])((void(*)(void*))(gamebase+items))(api);
}
static void*scout_crystals(void){
 uintptr_t*v=(uintptr_t*)((char*)scout_api()+S_ITEMS_OFFSET);
 for(void**p=(void**)v[0];p&&(uintptr_t)p<v[1];p++)if(*p&&*(uint32_t*)*p==SCOUT_REPLACE_ITEM)return (char*)*p+sizeof(void*);
 return NULL;
}
static void scout_sync_inventory(void){
 uintptr_t*v=(uintptr_t*)((char*)scout_api()+O_CHARS);
 for(void**p=(void**)v[0];p&&(uintptr_t)p<v[1];p++)if(*p){
  // O_CARD_ID identifies an owned copy, not its master character definition.
  uint32_t id=((uint32_t(*)(void*))(gamebase+A_UINT_GET))((char*)*p+S_MASTER_ID);
  for(unsigned i=0;i<SCOUT_COUNT;i++)if(scout_cards[i].id==id)scout_state.owned|=UINT64_C(1)<<i;
 }
 void*item=scout_crystals();if(item){int n=((int(*)(void*))(gamebase+A_INT_GET))(item);if(n>=0)scout_state.crystals=(uint32_t)n;}
}
static void scout_fail(void*f,int kind){
 void*cb=scout_callback(f);if(!cb)return;
 unsigned char ok=0;uintptr_t empty[20]={0};uint32_t status=500;void*null=NULL;
 if(kind==0)((void(*)(void*,void*,void*,void*))(*(uintptr_t**)cb)[6])(cb,empty,&ok,empty);
 else if(kind==1)((void(*)(void*,void*,void*))(*(uintptr_t**)cb)[6])(cb,&null,&ok);
 else ((void(*)(void*,void*,void*,void*,void*))(*(uintptr_t**)cb)[6])(cb,empty,&ok,&status,empty);
}
static void scout_list(void*self,void*path,void*auth,uint64_t user,void*cb){
 (void)auth;(void)user;scout_load_state();
 LOG("SCOUT list request path=%s",cppstr(path));
 if((strcmp(cppstr(path),"lottery/active-list")&&strcmp(cppstr(path),"lottery/active-list/102")&&strcmp(cppstr(path),"lottery/active-list/105"))||scout_status<0){scout_fail(cb,0);return;}
 scout_load_inventory();
 ScoutValue root={0};void*m=scout_map(&root);
 ScoutValue*rows=scout_array(m,"lottery_list",1);void*pool=scout_map(rows),*info=scout_object(pool,"info");
 scout_num(info,"id",SCOUT_POOL_ID);scout_num(info,"type",2);
 scout_text(info,"name","The Accelerating Reality : Ordinal Scale Scout");
 scout_text(info,"description",SCOUT_DESCRIPTION);
 scout_num(info,"opened_at",1);scout_num(info,"closed_at",2145916800u);
 scout_num(info,"background_color",0x003344ff);scout_num(info,"font_color",0xffffffff);
 ScoutValue*items=scout_array(pool,"item",5);unsigned j=0;
 for(unsigned i=0;i<SCOUT_COUNT;i++)if(scout_cards[i].rarity==4){void*r=scout_map(items+j++);scout_num(r,"item_type",2);scout_num(r,"item_id",scout_cards[i].id);scout_num(r,"amount",1);scout_num(r,"animation_rarity",4);}
 ScoutValue*prices=scout_array(pool,"price_list",2);
 for(unsigned i=0;i<2;i++){void*r=scout_map(prices+i);scout_num(r,"consume_type",1);scout_num(r,"count_type",i+1);scout_num(r,"price",0);scout_num(r,"remain_limit_count",0);}
 scout_array(m,"new_lottery_ids",0);
 scout_parse(S_LIST_PARSE,self,cb,m);scout_destroy(&root);LOG("SCOUT active-list delivered pool=%u",SCOUT_POOL_ID);
}
static void scout_detail(void*self,void*path,void*auth,uint64_t user,void*cb){
 (void)auth;(void)user;
 if(strcmp(cppstr(path),"lottery/character/detail/29991")){scout_fail(cb,1);return;}
 ScoutValue root={0};void*m=scout_map(&root),*data=scout_object(m,"data");
 ScoutValue*rows=scout_array(data,"lottery_item_list",SCOUT_COUNT);
 for(unsigned i=0;i<SCOUT_COUNT;i++){void*r=scout_map(rows+i);unsigned tier=scout_cards[i].rarity,n=0;
  for(unsigned j=0;j<SCOUT_COUNT;j++)if(scout_cards[j].rarity==tier)n++;
  unsigned rate=tier==4?SCOUT_RATE_4:tier==3?SCOUT_RATE_3:SCOUT_RATE_2;
  scout_num(r,"item_id",scout_cards[i].id);scout_num(r,"ratio",rate*1000/n);
 }
 // Native ratio display uses integers; exact tier probabilities and division
 // are stated in the pool description and are generated from the same roster.
 void*ratios=scout_object(data,"rarity_ratio_list");
 scout_num(ratios,"2",SCOUT_RATE_2*1000);scout_num(ratios,"3",SCOUT_RATE_3*1000);scout_num(ratios,"4",SCOUT_RATE_4*1000);
 void*replace=scout_object(data,"replace_item_list");scout_num(replace,"2",SCOUT_REPLACE_ITEM);scout_num(replace,"3",SCOUT_REPLACE_ITEM);scout_num(replace,"4",SCOUT_REPLACE_ITEM);
 scout_parse(S_DETAIL_PARSE,self,cb,m);scout_destroy(&root);LOG("SCOUT detail delivered");
}
static int scout_random(void*ctx,uint32_t*out){return fread(out,sizeof(*out),1,(FILE*)ctx)==1?0:-1;}
static ScoutVector (*scout_stills_original)(void*,int,int);
static ScoutVector scout_still_images(void*self,int group,int count){
 // Native code uses opendir, which cannot enumerate a directory inside an APK.
 // Supply its original asset_hash group as C++ strings; the native scene still
 // chooses the group and replaces the seven animated still texture slots.
 if(count!=7)return scout_stills_original(self,group,count);
 if(group<1)group=1;if(group>3)group=3;
 unsigned indices[36],n=0;
 for(unsigned i=0;i<sizeof(scout_stills)/sizeof(*scout_stills);i++)
  if(scout_stills[i].group==(unsigned)group)indices[n++]=i;
 FILE*rng=fopen("/dev/urandom","rb");
 if(!rng||n<(unsigned)count){if(rng)fclose(rng);return scout_stills_original(self,group,count);}
 for(unsigned i=n;i>1;i--){
  uint32_t value,threshold=(uint32_t)(-i)%i;
  do{if(scout_random(rng,&value)){fclose(rng);return scout_stills_original(self,group,count);}}while(value<threshold);
  unsigned j=value%i,tmp=indices[i-1];indices[i-1]=indices[j];indices[j]=tmp;
 }
 fclose(rng);
 const size_t stride=3*sizeof(void*);char*data=scout_alloc((size_t)count*stride);
 for(int i=0;i<count;i++)scout_string(data+(size_t)i*stride,scout_stills[indices[i]].path);
 ScoutVector result={data,data+(size_t)count*stride,data+(size_t)count*stride};
 LOG("SCOUT FIX3 still group=%d configured=%u selected=%d",group,n,count);return result;
}
static int scout_install_stills(uintptr_t base){
#if defined(__arm__)
 const uintptr_t entry=0x9b5e1c;
 const unsigned char old[]={0x2d,0xe9,0xf0,0x4f,0x9b,0xb0,0x07,0x46};
#else
 const uintptr_t entry=0x1165d1c;
 const unsigned char old[]={0xfc,0x6f,0xba,0xa9,0xfa,0x67,0x01,0xa9,0xf8,0x5f,0x02,0xa9,0xf6,0x57,0x03,0xa9};
#endif
 scout_stills_original=(ScoutVector(*)(void*,int,int))hook_function(base+entry,(void*)scout_still_images,old,sizeof(old));
 return scout_stills_original!=NULL;
}
static void scout_draw_request(void*self,void*path,void*auth,uint64_t user,void*map,void*cb){
 (void)auth;(void)user;scout_load_state();
 unsigned count_type=map_int(map,"count_type"),count=count_type==1?1:count_type==2?11:0;
 if(strcmp(cppstr(path),"lottery/draw")||map_int(map,"master_lottery_id")!=SCOUT_POOL_ID||!count||map_int(map,"step")||scout_status<0){scout_fail(cb,2);return;}
 if(pthread_mutex_trylock(&scout_mutex)){scout_fail(cb,2);return;}
 if(scout_busy){pthread_mutex_unlock(&scout_mutex);scout_fail(cb,2);return;}
 scout_busy=1;scout_sync_inventory();ScoutState before=scout_state;
 FILE*rng=fopen("/dev/urandom","rb");int result=rng?scout_draw(scout_path,&scout_state,scout_cards,scout_state.request+1,count,scout_random,rng):-1;if(rng)fclose(rng);
 if(result<0){scout_state=before;scout_busy=0;pthread_mutex_unlock(&scout_mutex);scout_fail(cb,2);return;}
 scout_status=1;
 ScoutValue root={0};void*m=scout_map(&root),*data=scout_object(m,"data");ScoutValue*items=scout_array(data,"items",count);
 for(unsigned i=0;i<count;i++){
  ScoutResult*r=scout_state.results+i;void*item=scout_map(items+i);
  scout_num(item,"master_data_id",r->id);scout_num(item,"item_type",2);scout_num(item,"amount",1);scout_num(item,"animation_rarity",r->rarity);
  scout_num(item,"user_data_id",r->owned?0:r->id);
  scout_num(item,"character_replace_item_id",r->owned?SCOUT_REPLACE_ITEM:0);scout_num(item,"replace_item_amount",r->replacement);
 }
 scout_num(data,"remain_resource",*(uint32_t*)((char*)scout_api()+S_BALANCE_OFFSET));
 scout_num(data,"new_price",0);scout_num(data,"remain_limit_count",0);
 scout_parse(S_DRAW_PARSE,self,cb,m);scout_destroy(&root);
 void*crystals=scout_crystals();if(crystals)((void(*)(void*,int))(gamebase+A_INT_SET))(crystals,(int)scout_state.crystals);
 LOG("SCOUT committed request=%llu count=%u crystals=%u",(unsigned long long)scout_state.request,count,scout_state.crystals);
 scout_busy=0;pthread_mutex_unlock(&scout_mutex);
}
typedef void(*ScoutFetch)(void*,void*,void*,uint64_t,void*);
static ScoutFetch scout_original_items;
typedef struct {uintptr_t*vtable;void*original;} ScoutItemsCallback;
static void scout_items_callback(ScoutItemsCallback*self,void**value,unsigned char*ok,void*error){
 scout_load_state();
 if(*ok&&value&&*value&&scout_status==1){uintptr_t*v=*value;
  for(void**p=(void**)v[0];p&&(uintptr_t)p<v[1];p++)if(*p&&*(uint32_t*)*p==SCOUT_REPLACE_ITEM)
   ((void(*)(void*,int))(gamebase+A_INT_SET))((char*)*p+sizeof(void*),(int)scout_state.crystals);
 }
 void*cb=scout_callback(self->original);((void(*)(void*,void**,unsigned char*,void*))(*(uintptr_t**)cb)[6])(cb,value,ok,error);
}
static uintptr_t scout_items_vtable[7]={0,0,0,0,0,0,(uintptr_t)scout_items_callback};
static void (*scout_shop_original)(void*,void*);
static void scout_shop_event(void*self,void*event){
#if defined(__arm__)
 const unsigned event_data=0x14,type_offset=0x14,change_slot=169;
 const uintptr_t tutorial_get=0x69eed5,tutorial_active=0x696059,audio_get=0x7bcfd5,audio_fade=0x7bf2f1;
#else
 const unsigned event_data=0x20,type_offset=0x24,change_slot=169;
 const uintptr_t tutorial_get=0xc9879c,tutorial_active=0xc8c680,audio_get=0xe6a9ac,audio_fade=0xe6e7ec;
#endif
 void*data=event?*(void**)((char*)event+event_data):NULL;
 if(!data||*(uint32_t*)((char*)data+type_offset)!=2){scout_shop_original(self,event);return;}
 void*tutorial=((void*(*)(void))(gamebase+tutorial_get))();
 if(((int(*)(void*))(gamebase+tutorial_active))(tutorial)&1){scout_shop_original(self,event);return;}
 // Only character Scout bypasses the original constant offline-mode guard.
 // Retain the native audio fade and virtual scene-change readiness checks.
 void*audio=((void*(*)(void))(gamebase+audio_get))();
 ((void(*)(void*,float))(gamebase+audio_fade))(audio,0.5f);
 int ok=((int(*)(void*,unsigned,unsigned,unsigned))(*(uintptr_t**)self)[change_slot])(self,10,102,0);
 LOG("SCOUT FIX2 character scene transition accepted=%d",ok);
}
static int scout_install_scene(uintptr_t base){
#if defined(__arm__)
 const uintptr_t entry=0x5ac0ac;
 const unsigned char old[]={0x2d,0xe9,0x30,0x48,0x0d,0x46,0x04,0x46};
#else
 const uintptr_t entry=0xb2377c;
 const unsigned char old[]={0xf4,0x4f,0xbe,0xa9,0xfd,0x7b,0x01,0xa9,0xfd,0x43,0x00,0x91,0xf4,0x03,0x01,0xaa};
#endif
 scout_shop_original=(void(*)(void*,void*))hook_function(base+entry,(void*)scout_shop_event,old,sizeof(old));
 return scout_shop_original!=NULL;
}
// FooterMenuUI::init hard-disables the legacy "home_shop" (SCOUT) entry.
// Keep its original enum-13 -> character-lottery enum-23 click handler.
// Do not unlock the other intentionally unavailable offline features.
static int scout_entry_patch(uintptr_t base,int apply){
#if defined(__arm__)
 const uintptr_t sites[]={0x9c00d0,0x9c0138};
 const unsigned char old[][2]={{0x01,0x21},{0x00,0x21}};
 const unsigned char replacement[][2]={{0x00,0x21},{0x01,0x21}};
#else
 const uintptr_t sites[]={0x1173c4c,0x1173cc4};
 const unsigned char old[][4]={{0xe1,0x03,0x00,0x32},{0xe1,0x03,0x1f,0x2a}};
 const unsigned char replacement[][4]={{0xe1,0x03,0x1f,0x2a},{0x21,0x00,0x80,0x52}};
#endif
 for(unsigned i=0;i<2;i++)if(memcmp((void*)(base+sites[i]),old[i],sizeof(old[i])))return 0;
 if(!apply)return 1;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(base+sites[0])&~((uintptr_t)page-1);
 if(((base+sites[1]+sizeof(old[1])-1)&~((uintptr_t)page-1))!=start)return 0;
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE|PROT_EXEC))return 0;
 for(unsigned i=0;i<2;i++)memcpy((void*)(base+sites[i]),replacement[i],sizeof(replacement[i]));
 __builtin___clear_cache((char*)(base+sites[0]),(char*)(base+sites[1]+sizeof(old[1])));
 if(mprotect((void*)start,page,PROT_READ|PROT_EXEC))return 0;
 LOG("SCOUT FIX1 footer unlocked; native character-lottery route retained");return 1;
}
static void scout_fetch_items(void*a,void*b,void*c,uint64_t user,void*cb){
 ScoutItemsCallback proxy={scout_items_vtable,cb};uintptr_t function[5]={0};*(void**)((char*)function+O_CALLBACK)=&proxy;
 scout_original_items(a,b,c,user,function);
}
static int install_scout(uintptr_t base){
#if defined(__arm__)
 uintptr_t table=0x1438bcc,expected[]={0xaa2f25,0xaa2f29,0xaa2f2d};
 uintptr_t items=0xa9d2a1;
#else
 uintptr_t table=0x2202188,expected[]={0x12c6d14,0x12c6d18,0x12c6d1c};
 uintptr_t items=0x12bd0cc;
#endif
 uintptr_t*driver=(uintptr_t*)(base+table);
 for(unsigned i=0;i<3;i++)if(driver[83+i]!=base+expected[i])return 0;
 if(driver[21]!=base+items)return 0;
 if(!scout_entry_patch(base,0))return 0;
 scout_original_items=(ScoutFetch)driver[21];
 if(!profile_replace_pointer(driver+83,(uintptr_t)scout_list)||!profile_replace_pointer(driver+84,(uintptr_t)scout_detail)||!profile_replace_pointer(driver+85,(uintptr_t)scout_draw_request)||!profile_replace_pointer(driver+21,(uintptr_t)scout_fetch_items))return 0;
 if(!scout_entry_patch(base,1))return 0;
 if(!scout_install_scene(base))return 0;
 if(!scout_install_stills(base))return 0;
 LOG("SCOUT installed native offline OS pool");return 1;
}
