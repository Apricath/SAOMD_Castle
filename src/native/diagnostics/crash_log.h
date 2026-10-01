// Minimal signal-safe record. No stdio, allocator, mutex or unwinder in handler.
static int crashfd=-1;
static struct sigaction previous_crash[NSIG];
static volatile sig_atomic_t recording_crash;
static const int crash_signals[]={SIGSEGV,SIGBUS,SIGILL,SIGFPE,SIGABRT};
static char *crash_text(char*p,const char*s){while(*s)*p++=*s++;return p;}
static char *crash_hex(char*p,uintptr_t n){
 *p++='0';*p++='x';for(int i=(int)sizeof(n)*2-1;i>=0;i--)*p++="0123456789abcdef"[(n>>(i*4))&15];return p;
}
static void crash_registers(int sig,siginfo_t *info,void *raw){
 if(!recording_crash){
  recording_crash=1;char buf[1536],*p=buf;ucontext_t *ctx=raw;
  p=crash_text(p,"R20 NATIVE signal=");p=crash_hex(p,(uintptr_t)sig);
  p=crash_text(p," fault=");p=crash_hex(p,(uintptr_t)info->si_addr);
  p=crash_text(p," game_base=");p=crash_hex(p,gamebase);
#if defined(__arm__)
  uintptr_t pc=ctx->uc_mcontext.arm_pc,lr=ctx->uc_mcontext.arm_lr,sp=ctx->uc_mcontext.arm_sp;
#else
  uintptr_t pc=ctx->uc_mcontext.pc,lr=ctx->uc_mcontext.regs[30],sp=ctx->uc_mcontext.sp;
#endif
  p=crash_text(p," pc=");p=crash_hex(p,pc);p=crash_text(p," lr=");p=crash_hex(p,lr);
  p=crash_text(p," sp=");p=crash_hex(p,sp);p=crash_text(p," pc_minus_game_base=");p=crash_hex(p,pc-gamebase);
  p=crash_text(p," event=");p=crash_hex(p,active_event);p=crash_text(p," quest=");p=crash_hex(p,active_quest);
  p=crash_text(p," stage=");p=crash_hex(p,watched_stage);
#if defined(__aarch64__)
  for(unsigned i=0;i<31;i++){p=crash_text(p," x");*p++='0'+i/10;*p++='0'+i%10;*p++='=';p=crash_hex(p,ctx->uc_mcontext.regs[i]);}
#endif
  *p++='\n';if(crashfd>=0){ssize_t unused=write(crashfd,buf,(size_t)(p-buf));(void)unused;}
 }
 // Preserve Android's previously installed crash reporter and signal behavior.
 struct sigaction old=previous_crash[sig];
 if(old.sa_handler!=SIG_DFL&&old.sa_handler!=SIG_IGN&&old.sa_handler){
  if(old.sa_flags&SA_SIGINFO)old.sa_sigaction(sig,info,raw);else old.sa_handler(sig);
 }
 sigaction(sig,&old,NULL);
 if(old.sa_handler==SIG_IGN){struct sigaction def={0};def.sa_handler=SIG_DFL;sigemptyset(&def.sa_mask);sigaction(sig,&def,NULL);}
 syscall(__NR_tgkill,getpid(),syscall(__NR_gettid),sig);
}
static void install_crash_log(void){
 char path[300];snprintf(path,sizeof(path),"%s",logfile);
 char *slash=strrchr(path,'/');if(!slash)return;
 snprintf(slash+1,sizeof(path)-(size_t)(slash+1-path),"castle_native_crash.txt");
 struct stat st;if(!stat(path,&st)&&st.st_size>65536){char old[320];snprintf(old,sizeof(old),"%s.previous",path);rename(path,old);}
 crashfd=open(path,O_WRONLY|O_APPEND|O_CREAT|O_CLOEXEC,0600);
 if(crashfd<0)LOG("Native crash log open failed errno=%d",errno);
 struct sigaction sa={0};sa.sa_sigaction=crash_registers;sa.sa_flags=SA_SIGINFO|SA_ONSTACK;sigemptyset(&sa.sa_mask);
 int failures=0;
 for(unsigned i=0;i<sizeof(crash_signals)/sizeof(crash_signals[0]);i++)if(sigaction(crash_signals[i],&sa,&previous_crash[crash_signals[i]])){
  failures++;LOG("Native crash handler install failed signal=%d errno=%d",crash_signals[i],errno);
 }
 LOG("Native crash register logging ABI=%u fd=%d handler_failures=%d",(unsigned)(sizeof(void*)*8),crashfd,failures);
}
