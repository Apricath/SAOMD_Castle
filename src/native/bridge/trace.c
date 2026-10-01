// Diagnostic adapter for this exact offline build. Never changes battle/save data.
#define _GNU_SOURCE
#include <link.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <stdio.h>
#include <stdarg.h>
#include <time.h>
#include <pthread.h>
#include <stdlib.h>
#include <errno.h>
#include <android/log.h>
#ifdef CASTLE_EXPERIMENT
#include <signal.h>
#include <ucontext.h>
#include <fcntl.h>
#endif
static char logfile[256];
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static void logline(const char *fmt,...) {
 char line[1024];va_list ap;va_start(ap,fmt);vsnprintf(line,sizeof(line),fmt,ap);va_end(ap);
 __android_log_write(ANDROID_LOG_INFO,"CastleTrace",line);
 if(!logfile[0])return;
 pthread_mutex_lock(&lock);
 struct stat st;
 if(!stat(logfile,&st)&&st.st_size>1024*1024){char old[280];snprintf(old,sizeof(old),"%s.previous",logfile);rename(logfile,old);}
 FILE *f=fopen(logfile,"a");if(f){fprintf(f,"%lld %s\n",(long long)time(0),line);fclose(f);}
 pthread_mutex_unlock(&lock);
}
#define LOG(...) logline(__VA_ARGS__)
typedef void (*Api)(void*,void*,void*,uint64_t,void*,void*);
static Api original[6];
static uintptr_t gamebase;
static const char *cppstr(const void *p);
#ifdef CASTLE_EXPERIMENT
#include "bridge.h"
#ifdef RESTORE_PROFILE
#include "profile/profile_bridge.h"
#include "scout/scout_bridge.h"
#endif
#include <sys/syscall.h>
#include "diagnostics/crash_log.h"
#endif
static const char *cppstr(const void *p) {
 const unsigned char *s=p;
 return (s[0]&1) ? *(const char**)(s+2*sizeof(void*)) : (const char*)(s+1);
}
static void call(int slot,void *self,void *path,void *auth,uint64_t user,void *map,void *cb) {
 // Authentication/user values intentionally never logged.
 LOG("API slot=%d path=%s",slot,cppstr(path));
 const uintptr_t *m=map;
 if(slot!=5 && m && m[3]<128){
  const uintptr_t *node=(const uintptr_t*)m[2];
  for(unsigned n=0;node && n<m[3];n++,node=(const uintptr_t*)node[0]){
   const uint32_t *v=(const uint32_t*)((const char*)node+(sizeof(void*)==4?24:40));
   LOG("arg %.128s type=%u raw=%08x %08x",cppstr(node+2),v[2],v[0],v[1]);
  }
 }
#ifdef CASTLE_EXPERIMENT
 if(bridge_before(slot,gamebase,map)){if(slot==3||slot==2)reject_save(cb);else reject_entry(cb);return;}
#endif
 original[slot](self,path,auth,user,map,cb);
#ifdef CASTLE_EXPERIMENT
 bridge_probe(slot,gamebase,map);
#endif
 LOG("API returned slot=%d",slot);
}
#define WRAPPER(N) static void wrap##N(void*a,void*b,void*c,uint64_t d,void*e,void*f){call(N,a,b,c,d,e,f);}
WRAPPER(0) WRAPPER(1) WRAPPER(2) WRAPPER(3) WRAPPER(4) WRAPPER(5)
static int visit(struct dl_phdr_info *i,size_t size,void *unused) {
 (void)size;(void)unused;
 if(!strstr(i->dlpi_name,"libcocos2dcpp.so"))return 0;
 uintptr_t base=i->dlpi_addr;
 gamebase=base;
#ifdef CASTLE_EXPERIMENT
 if(!install_bridge(base)){state_error=1;LOG("Bridge installation failed; Castle entry blocked");return 1;}
#ifdef RESTORE_PROFILE
 if(!install_profile(base)){LOG("Profile installation failed");return 1;}
 if(!install_scout(base)){LOG("Scout installation failed");return 1;}
#endif
#endif
 const unsigned slots[]={10,113,114,11,2,4};
#if defined(__arm__)
 uintptr_t *table=(uintptr_t*)(base+0x1438bcc);
 const uintptr_t expected[]={0xaa0b95,0xaa3fb9,0xaa40cd,0xaa0e25,0xa9bab5,0xa9f329};
#elif defined(__aarch64__)
 uintptr_t *table=(uintptr_t*)(base+0x2202188);
 const uintptr_t expected[]={0x12c35e4,0x12c83d8,0x12c8524,0x12c3a04,0x12baad0,0x12c088c};
#else
#error Unsupported ABI
#endif
 Api wrappers[]={wrap0,wrap1,wrap2,wrap3,wrap4,wrap5};
#ifdef CASTLE_EXPERIMENT
 const int count=6;
#else
 const int count=5;
#endif
 for(int j=0;j<count;j++)if(table[slots[j]]!=base+expected[j]){
  LOG("Refusing unknown native build at slot %d",j);return 1;
 }
 long page=sysconf(_SC_PAGESIZE);
 uintptr_t start=(uintptr_t)table&~((uintptr_t)page-1);
 if(mprotect((void*)start,page,PROT_READ|PROT_WRITE)){LOG("mprotect failed");return 1;}
 for(int j=0;j<count;j++){original[j]=(Api)table[slots[j]];table[slots[j]]=(uintptr_t)wrappers[j];}
 mprotect((void*)start,page,PROT_READ);
 LOG("Installed API adapter base=%p",(void*)base);
 return 1;
}
__attribute__((constructor)) static void init(void){
 char package[80]={0};FILE*f=fopen("/proc/self/cmdline","r");
 if(f){fread(package,1,sizeof(package)-1,f);fclose(f);}
 if(!strcmp(package,"com.bandainamcoent.saomdcr")||!strcmp(package,"com.bandainamcoent.saomdeu")){
  char dir[224];snprintf(dir,sizeof(dir),"/data/data/%s/files",package);mkdir(dir,0700);
  snprintf(logfile,sizeof(logfile),"%s/castle_trace.txt",dir);
 }
#ifdef CASTLE_EXPERIMENT
#ifdef CASTLE_BUILD_PHONE
 LOG("R24 Castle launch ABI=%u state=4 slay=1 scout=1 release=phone fix=5",(unsigned)(sizeof(void*)*8));
#else
 LOG("R24 Castle launch ABI=%u state=4 slay=1 scout=1 release=emulator fix=5",(unsigned)(sizeof(void*)*8));
#endif
#else
 LOG("R3 diagnostic launch ABI=%u gameplay=R2",(unsigned)(sizeof(void*)*8));
#endif
 dl_iterate_phdr(visit,0);
#ifdef CASTLE_EXPERIMENT
 install_crash_log();
#endif
}
