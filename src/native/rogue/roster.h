// Prune only the temporary display vector, after the native Filter has run.
// The canonical inventory, equipment, Filter preferences and sorting survive.
#include "rogue/filter_ui.h"
static void(*slay_roster_original)(void*),(*slay_edit_original)(void*);
static void(*slay_filter_original)(void*,unsigned);
static int slay_roster_context;
static void slay_filter(void*vector,unsigned context){
 slay_filter_original(vector,context);
 // Native Edit Party also refreshes through directly bound member callbacks.
 // The common Filter hook must enforce an applied Slay toggle on that path.
 if(!(slay_roster_context||(active_event==SLAY_EVENT&&context==1&&slay_available_only))||!slay_ready())return;
 slay_sort_context=context;
 uintptr_t*v=vector,*begin=(uintptr_t*)v[0],*end=(uintptr_t*)v[1];
 if(end<begin||end-begin>10000)return;
 uintptr_t*write=begin;
 for(uintptr_t*read=begin;read<end;read++){
  CastleCardFacts f=tag_character(gamebase,(void*)*read);SlayStatus*c=slay_status(&slay,f.master_id);
  if(c&&c->owned&&(!slay_available_only||slay_card_available(c,slay_use_limit(&slay.state))))*write++=*read;
 }
 v[1]=(uintptr_t)write;
 LOG("SLAY roster owned Filter: %u / %u",(unsigned)(write-begin),(unsigned)(end-begin));
}
static void slay_roster_refresh_with(void*self,void(*original)(void*)){
 int previous=slay_roster_context;slay_roster_context=0;
 if(active_event==SLAY_EVENT){
#if defined(__arm__)
  const uintptr_t parents[]={0x147b6cc,0x145d244,0x148681c,0x1486b84};
#else
  const uintptr_t parents[]={0x22850e0,0x22473c0,0x229bab0,0x229c1a0};
#endif
  void*p=self;
  for(unsigned depth=0;p&&depth<64;depth++,p=node_parent(p)){
   for(unsigned i=0;i<sizeof(parents)/sizeof(parents[0]);i++)
    if(*(uintptr_t*)p==gamebase+parents[i]){slay_roster_context=1;break;}
   if(slay_roster_context)break;
  }
 }
 original(self);slay_roster_context=previous;
}
static void slay_roster_refresh(void*self){slay_roster_refresh_with(self,slay_roster_original);}
static void slay_edit_refresh(void*self){slay_roster_refresh_with(self,slay_edit_original);}
static int install_slay_roster(uintptr_t base){
 if(!install_slay_sort(base))return 0;
#if defined(__arm__)
 const uintptr_t table=0x14f39ac,refresh=0x9e2005,edit_table=0x14f3e18,edit_refresh=0x9e4399,filter=0x883364;
 const unsigned char expected[]={0x2d,0xe9,0xf0,0x4f,0xa5,0xb0,0x81,0x46};
#else
 const uintptr_t table=0x237a900,refresh=0x11a8758,edit_table=0x237b220,edit_refresh=0x11abbe0,filter=0xfa0a40;
 const unsigned char expected[]={0xfc,0x6f,0xba,0xa9,0xfa,0x67,0x01,0xa9,0xf8,0x5f,0x02,0xa9,0xf6,0x57,0x03,0xa9};
#endif
 uintptr_t*slot=(uintptr_t*)(base+table)+230;
 uintptr_t*edit_slot=(uintptr_t*)(base+edit_table)+232;
 if(*slot!=base+refresh||*edit_slot!=base+edit_refresh)return 0;
 slay_filter_original=(void(*)(void*,unsigned))hook_function(base+filter,(void*)slay_filter,expected,sizeof(expected));
 if(!slay_filter_original)return 0;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(uintptr_t)slot&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE))return 0;
 slay_roster_original=(void(*)(void*))*slot;*slot=(uintptr_t)slay_roster_refresh;
 if(mprotect((void*)start,page,PROT_READ))return 0;
 start=(uintptr_t)edit_slot&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE))return 0;
 slay_edit_original=(void(*)(void*))*edit_slot;*edit_slot=(uintptr_t)slay_edit_refresh;
 return !mprotect((void*)start,page,PROT_READ);
}
