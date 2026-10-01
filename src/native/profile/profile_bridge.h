// Local-only replacement for the original profile editor's retired endpoints.
#include "profile.h"
static OfflineProfile local_profile;
static int local_profile_loaded,local_profile_status;
static char local_profile_path[256];
typedef void (*FetchProfileUser)(void*,void*,void*,uint64_t,void*);
typedef void (*FetchProfiles)(void*,void*,void*,uint64_t,void*,int,int,int,int);
static FetchProfileUser profile_fetch_original;
static FetchProfiles profiles_fetch_original;
static Api profile_edit_original;
static void (*profile_filter_original)(void*,void*,void*);
static void load_local_profile(void){
 if(local_profile_loaded)return;
 char package[80]={0};FILE*f=fopen("/proc/self/cmdline","r");if(f){fread(package,1,sizeof(package)-1,f);fclose(f);}
 snprintf(local_profile_path,sizeof(local_profile_path),"/data/data/%s/files/offline-profile-v1.bin",package);
 local_profile_status=profile_load(local_profile_path,&local_profile);local_profile_loaded=1;
 LOG("Offline profile load=%d",local_profile_status);
}
static void profile_assign(void*dest,const char*text){
#if defined(__arm__)
 ((void(*)(void*,const char*,size_t))(gamebase+0x59f199))(dest,text,strlen(text));
#else
 ((void(*)(void*,const char*))(gamebase+0xb42c9c))(dest,text);
#endif
}
static void profile_apply(void*user){
 if(!user||local_profile_status!=1)return;
 // This offline driver's own user ID is 1. Do not rename fabricated supporters.
 if(*(uint64_t*)user!=1)return;
 profile_assign((char*)user+8,local_profile.name);
 profile_assign((char*)user+(sizeof(void*)==4?0x14:0x20),local_profile.comment);
}
typedef struct {uintptr_t*vtable;void*original;int profiles;} ProfileCallback;
static void profile_user_callback(ProfileCallback*self,void**value,unsigned char*ok,void*error){
 if(*ok&&value&&*value){
  if(self->profiles){
   uintptr_t*vector=*value;void**p=(void**)vector[0],**end=(void**)vector[1];
   if(p&&end>=p&&(uintptr_t)(end-p)<10000)for(;p<end;p++)if(*p)profile_apply(*(void**)*p);
  }else profile_apply(*value);
 }
 void*cb=*(void**)((char*)self->original+O_CALLBACK);
 ((void(*)(void*,void**,unsigned char*,void*))(*(uintptr_t**)cb)[6])(cb,value,ok,error);
}
static uintptr_t profile_callback_vtable[7]={0,0,0,0,0,0,(uintptr_t)profile_user_callback};
static void profile_fetch(void*a,void*b,void*c,uint64_t user,void*callback){
 load_local_profile();ProfileCallback proxy={profile_callback_vtable,callback,0};
 uintptr_t function[5]={0};*(void**)((char*)function+O_CALLBACK)=&proxy;
 // The pristine DummyDriver invokes this callback synchronously and never copies it.
 profile_fetch_original(a,b,c,user,function);
}
static void profiles_fetch(void*a,void*b,void*c,uint64_t user,void*callback,int d,int e,int f,int g){
 load_local_profile();ProfileCallback proxy={profile_callback_vtable,callback,1};
 uintptr_t function[5]={0};*(void**)((char*)function+O_CALLBACK)=&proxy;
 profiles_fetch_original(a,b,c,user,function,d,e,f,g);
}
static void profile_failure(void*callback){
 void*cb=*(void**)((char*)callback+O_CALLBACK);unsigned char ok=0;uint32_t status=500;
 if(cb)((void(*)(void*,unsigned char*,uint32_t*))(*(uintptr_t**)cb)[6])(cb,&ok,&status);
}
static const char*profile_map_text(void*map,const char*key){
 uint32_t*v=map_value(map,key);return v&&v[2]==9&&*(void**)v?cppstr(*(void**)v):NULL;
}
static void profile_edit(void*a,void*b,void*c,uint64_t user,void*map,void*callback){
 load_local_profile();
 if(local_profile_status<0){profile_failure(callback);return;}
 const char*name=profile_map_text(map,"name"),*comment=profile_map_text(map,"comment");
 OfflineProfile next=local_profile;
 if(local_profile_status!=1){strcpy(next.name,"Kirito");strcpy(next.comment,"Let's do this!");}
 if((name&&strlen(name)>=sizeof(next.name))||(comment&&strlen(comment)>=sizeof(next.comment))){profile_failure(callback);return;}
 if(name)strcpy(next.name,name);
 if(comment)strcpy(next.comment,comment);
 if((!name&&!comment)||profile_store(local_profile_path,&next)){LOG("Offline profile save rejected");profile_failure(callback);return;}
 local_profile=next;local_profile_status=1;
 profile_edit_original(a,b,c,user,map,callback);
 LOG("Offline profile saved");
}
static void profile_filter(void*self,void*text,void*callback){
 uintptr_t caller=(uintptr_t)__builtin_return_address(0)-gamebase;
#if defined(__arm__)
 int editing=caller>=0xa64900&&caller<0xa64f85;
#else
 int editing=caller>=0x1268a70&&caller<0x1269344;
#endif
 if(!editing){profile_filter_original(self,text,callback);return;}
 // The original editor retains its name-length/empty-name checks. This profile
 // is never published; its removed network text-check service is unnecessary.
 void*cb=*(void**)((char*)callback+O_CALLBACK);int accepted=2;
 if(cb)((void(*)(void*,int*))(*(uintptr_t**)cb)[6])(cb,&accepted);
}
static int profile_replace_pointer(uintptr_t*slot,uintptr_t replacement){
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(uintptr_t)slot&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE))return 0;
 *slot=replacement;return mprotect((void*)start,page,PROT_READ)==0;
}
static int install_profile(uintptr_t base){
#if defined(__arm__)
 uintptr_t table=0x1438bcc,filter=0x1433d30,fetch=0xa9ca11,edit=0xa9d56d,profiles=0xa9eab1,filterfn=0x992e25,button=0xb9c1e8;
 const unsigned char old[]={0x00,0x21},enabled[]={0x01,0x21};
#else
 uintptr_t table=0x2202188,filter=0x21f8478,fetch=0x12bc3bc,edit=0x12bd528,profiles=0x12bfa98,filterfn=0x1133270,button=0x144aad8;
 const unsigned char old[]={0xe1,0x03,0x1f,0x2a},enabled[]={0x21,0x00,0x80,0x52};
#endif
 uintptr_t*driver=(uintptr_t*)(base+table),*filtertable=(uintptr_t*)(base+filter);
 if(driver[17]!=base+fetch||driver[24]!=base+edit||driver[44]!=base+profiles||filtertable[7]!=base+filterfn||memcmp((void*)(base+button),old,sizeof(old)))return 0;
 profile_fetch_original=(FetchProfileUser)driver[17];profile_edit_original=(Api)driver[24];profiles_fetch_original=(FetchProfiles)driver[44];profile_filter_original=(void(*)(void*,void*,void*))filtertable[7];
 if(!profile_replace_pointer(driver+17,(uintptr_t)profile_fetch)||!profile_replace_pointer(driver+24,(uintptr_t)profile_edit)||!profile_replace_pointer(driver+44,(uintptr_t)profiles_fetch)||!profile_replace_pointer(filtertable+7,(uintptr_t)profile_filter))return 0;
 long page=sysconf(_SC_PAGESIZE);uintptr_t start=(base+button)&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE|PROT_EXEC))return 0;
 memcpy((void*)(base+button),enabled,sizeof(enabled));__builtin___clear_cache((char*)(base+button),(char*)(base+button+sizeof(enabled)));
 mprotect((void*)start,page,PROT_READ|PROT_EXEC);LOG("Installed local profile editor");return 1;
}
