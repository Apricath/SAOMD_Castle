// Provenance/ABI contracts: r10/interfaces.md. No guessed cocos Node vtables.
static void *(*quest_level_original)(void*,unsigned,unsigned);
static void (*quest_result_original)(void*,void*,void*,void*);
static void *castle_quest_level(void *api,unsigned key,unsigned difficulty){
 unsigned char *level=quest_level_original(api,key,difficulty);
 if(!level)return level;
 ensure_state();if(!engine)return level;
 const CastleQuest *q=NULL;
 for(unsigned i=0;i<sizeof(castle_quests)/sizeof(castle_quests[0]);i++)if(castle_quests[i].key==key){q=&castle_quests[i];break;}
 if(!q||*(uint32_t*)level!=key||level[4]!=1)return level;
 // QuestSelectButton reads playable (+5) before its built-in disabled/gray
 // branch. Its section trophy loop uses this same accessor for every checkpoint.
 level[5]=!state_error&&castle_unlocked(engine,castle_plans[q->plan].event,key);
 CastleScore score=castle_score(engine,key);
 level[0x19]=(unsigned char)score.rank;
 *(uint32_t*)(level+0xc)=score.clears;
#if defined(__arm__)
 const unsigned map_offset=0x1c;const uintptr_t subscript=0x705751;
#else
 const unsigned map_offset=0x20;const uintptr_t subscript=0xd416f8;
#endif
 for(unsigned char i=1;i<=3;i++){
  unsigned char *flag=((unsigned char*(*)(void*,void*))(gamebase+subscript))(level+map_offset,&i);
  *flag=(score.trophies>>(i-1))&1;
 }
 return level;
}
static void castle_quest_result(void *fn,void *result_ref,void *success_ref,void *message){
 unsigned char *result=result_ref?*(unsigned char**)result_ref:NULL;
 if(result&&engine&&success_ref&&*(unsigned char*)success_ref){
  CastleResult saved=castle_result(engine);
#if defined(__arm__)
  const unsigned quest_offset=0x48,rank_offset=0x58,time_offset=0x50,map_offset=0x6c;
#else
  const unsigned quest_offset=0x68,rank_offset=0x78,time_offset=0x70,map_offset=0x90;
#endif
  if(saved.valid&&saved.quest==*(uint32_t*)(result+quest_offset)){
   LOG("SCORE RESULT quest=%u native_rank=%u saved_rank=%u seconds=%.3f mask=%u",saved.quest,result[rank_offset],saved.rank,saved.seconds,saved.trophies);
   result[rank_offset]=(unsigned char)saved.rank;memcpy(result+time_offset,&saved.seconds,4);
   // libc++ map<uint8_t,pair<uint8_t,uint32_t>>. Only update existing
   // mission states; do not change ownership, tree topology or reward payloads.
   uintptr_t *map=(uintptr_t*)(result+map_offset),*sentinel=map+1,*node=(uintptr_t*)map[0];
   size_t pair_offset=(3*sizeof(void*)+1+3)&~(size_t)3;
   for(unsigned n=0;node&&node!=sentinel&&n<16;n++){
    unsigned char *pair=(unsigned char*)node+pair_offset;
    if(pair[0]>=1&&pair[0]<=3)pair[4]=(saved.trophies>>(pair[0]-1))&1;
    if(node[1]){node=(uintptr_t*)node[1];while(node[0])node=(uintptr_t*)node[0];}
    else {uintptr_t *child=node;node=(uintptr_t*)node[2];while(node!=sentinel&&node[0]!=(uintptr_t)child){child=node;node=(uintptr_t*)node[2];}}
   }
  }
 }
 quest_result_original(fn,result_ref,success_ref,message);
}
static int install_castle_progress(uintptr_t base){
#if defined(__arm__)
 const unsigned char expected[]={0x2d,0xe9,0xf0,0x4b,0x82,0xb0,0x90,0x46};
 const uintptr_t getter=0x75e6a0,table=0x142bbec,invoke=0x79efe9;
#else
 const unsigned char expected[]={0xf8,0x5f,0xbc,0xa9,0xf6,0x57,0x01,0xa9,0xf4,0x4f,0x02,0xa9,0xfd,0x7b,0x03,0xa9};
 const uintptr_t getter=0xdd3ae8,table=0x21e8290,invoke=0xe3c70c;
#endif
 uintptr_t *slot=(uintptr_t*)(base+table)+6;
 if(*slot!=base+invoke){LOG("Unknown QuestResult callback ABI");return 0;}
 quest_level_original=(void*(*)(void*,unsigned,unsigned))hook_function(base+getter,(void*)castle_quest_level,expected,sizeof(expected));
 if(!quest_level_original)return 0;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(uintptr_t)slot&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE))return 0;
 quest_result_original=(void(*)(void*,void*,void*,void*))*slot;*slot=(uintptr_t)castle_quest_result;
 mprotect((void*)start,page,PROT_READ);
 LOG("Installed persistent Castle trophies, original rank thresholds and list locks");return 1;
}
