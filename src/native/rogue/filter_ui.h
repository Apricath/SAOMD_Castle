// SortPopupUI's original libc++ callback ABI, verified on both architectures.
static int slay_available_only,slay_available_draft;
// Both native character rosters call Filter with context 1.
static unsigned slay_sort_context=1;
static void *slay_filter_dialog;
static int (*slay_sort_init_original)(void*,unsigned);
static void (*slay_sort_confirm_original)(void*,void*,unsigned);
typedef struct {const uintptr_t*vtable;void*dialog;} SlayFilterFunction;
static void slay_filter_function_destroy(SlayFilterFunction*s){(void)s;}
static void slay_filter_function_delete(SlayFilterFunction*s){free(s);}
static void*slay_filter_function_clone(SlayFilterFunction*s){SlayFilterFunction*p=malloc(sizeof(*p));if(p)*p=*s;return p;}
static void slay_filter_function_copy(SlayFilterFunction*s,SlayFilterFunction*p){*p=*s;}
static const char*const slay_filter_pages[]={"page_2_new","page_2_ver2"};
static void slay_available_label(void*dialog){
 for(unsigned i=0;i<2;i++){
  void*page=menu_find(dialog,slay_filter_pages[i]);
  if(page)menu_text(menu_find(page,"slay_available_label"),slay_available_draft?"Available\nonly: ON":"Available\nonly: OFF");
 }
}
static void slay_filter_function_invoke(SlayFilterFunction*s,void**sender,unsigned*type){
 (void)sender;if(!type||*type!=2||s->dialog!=slay_filter_dialog)return;
 slay_available_draft^=1;slay_available_label(s->dialog);menu_sound(0);
}
static void*slay_filter_function_target(SlayFilterFunction*s,void*t){(void)s;(void)t;return NULL;}
static const uintptr_t slay_filter_function_vtable[]={
 (uintptr_t)slay_filter_function_destroy,(uintptr_t)slay_filter_function_delete,
 (uintptr_t)slay_filter_function_clone,(uintptr_t)slay_filter_function_copy,
 (uintptr_t)slay_filter_function_destroy,(uintptr_t)slay_filter_function_delete,
 (uintptr_t)slay_filter_function_invoke,(uintptr_t)slay_filter_function_target,(uintptr_t)slay_filter_function_target
};
static int slay_sort_init(void*self,unsigned context){
 slay_filter_dialog=NULL;
 int ok=slay_sort_init_original(self,context);if(!ok)return ok;
 if(active_event!=SLAY_EVENT||context!=slay_sort_context||!slay_ready())return ok;
 slay_filter_dialog=self;slay_available_draft=slay_available_only;
 for(unsigned version=0;version<2;version++){
  void *page=menu_find(self,slay_filter_pages[version]),*row=page?menu_find(page,"panel_select"):NULL;
  void *button=row?menu_find(row,"slay_available_button"):NULL;if(!button)continue;
  const char*names[]={"button_select_all","button_select_none"};
  for(unsigned i=0;i<2;i++){void*n=menu_find(row,names[i]);if(n)((void(*)(void*,float))(*(uintptr_t**)n)[25])(n,130.0f+240.0f*i);}
  menu_visible(button,1);
  uintptr_t f[6]={0};SlayFilterFunction*fn=(SlayFilterFunction*)f;
  fn->vtable=slay_filter_function_vtable;fn->dialog=self;f[4]=(uintptr_t)fn;
#if defined(__arm__)
  const uintptr_t bind=0xd0e095;
#else
  const uintptr_t bind=0x16b047c;
#endif
  ((void(*)(void*,void*))(gamebase+bind))(button,f);
 }
 slay_available_label(self);
 LOG("SLAY Filter available toggle context=%u",context);return ok;
}
static void slay_sort_confirm(void*self,void*sender,unsigned type){
 // Commit before the native notification synchronously rebuilds the roster.
 // Cancel never enters this native OK handler; reopening discards its draft.
 if(type==2&&self==slay_filter_dialog&&active_event==SLAY_EVENT)slay_available_only=slay_available_draft;
 slay_sort_confirm_original(self,sender,type);
}
static int install_slay_sort(uintptr_t base){
#if defined(__arm__)
 const uintptr_t table=0x153edac,init=0xb9e635,confirm=0xba3109;
#else
 const uintptr_t table=0x2414e90,init=0x144d80c,confirm=0x145457c;
#endif
 uintptr_t*t=(uintptr_t*)(base+table);if(t[227]!=base+init||t[226]!=base+confirm)return 0;
 long page=sysconf(_SC_PAGESIZE);uintptr_t a=((uintptr_t)(t+226))&~((uintptr_t)page-1),end=(((uintptr_t)(t+228))+page-1)&~((uintptr_t)page-1);
 if(mprotect((void*)a,end-a,PROT_READ|PROT_WRITE))return 0;
 slay_sort_init_original=(int(*)(void*,unsigned))t[227];slay_sort_confirm_original=(void(*)(void*,void*,unsigned))t[226];
 t[227]=(uintptr_t)slay_sort_init;t[226]=(uintptr_t)slay_sort_confirm;
 return !mprotect((void*)a,end-a,PROT_READ);
}
