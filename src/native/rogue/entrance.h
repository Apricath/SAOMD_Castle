// Run after the native event-list refresh, when its dungeon labels exist.
// Hide only Slay's unsupported points area; other Castle headers stay native.
static void (*slay_entrance_original)(void*);
static void slay_entrance_refresh(void *layer){
 slay_entrance_original(layer);
 char *game=((void*(*)(void))(gamebase+A_GAME))();
 unsigned event=((unsigned(*)(void*))(gamebase+A_UINT_GET))(game+FLOW_GAME_EVENT);
 if(event!=SLAY_EVENT)return;
 void *dungeon=menu_find(layer,"node_dungeon");
 if(!dungeon)return;
 menu_visible(menu_find(dungeon,"node_event_point"),0);
 menu_visible(menu_find(dungeon,"text_dungeon_complete"),0);
}
static int install_slay_entrance(uintptr_t base){
#if defined(__arm__)
 const uintptr_t table=0x147b6cc,refresh=0x750581;
#else
 const uintptr_t table=0x22850e0,refresh=0xdbc21c;
#endif
 uintptr_t *slot=(uintptr_t*)(base+table)+203;
 if(*slot!=base+refresh)return 0;
 long size=sysconf(_SC_PAGESIZE);uintptr_t page=(uintptr_t)slot&~((uintptr_t)size-1);
 if(mprotect((void*)page,size,PROT_READ|PROT_WRITE))return 0;
 slay_entrance_original=(void(*)(void*))*slot;*slot=(uintptr_t)slay_entrance_refresh;
 return !mprotect((void*)page,size,PROT_READ);
}
