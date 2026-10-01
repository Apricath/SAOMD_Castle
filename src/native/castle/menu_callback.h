// Original client's libc++ std::function<void()> ABI (not the build NDK ABI).
// Both ABIs: four pointer-width inline words, then the implementation pointer;
// virtual slots 2/3 clone, 4/5 destroy, 6 invoke. See R21 release evidence.
typedef struct {
 unsigned refs,called,event,mode,key,page,tag;
 void *period,*dialog;
 char command[100];
} MenuClose;
typedef struct {const uintptr_t *vtable;MenuClose *context;} MenuFunction;
static void *menu_closing;
static int menu_dispatch(MenuClose *context);
static void menu_function_destroy(MenuFunction *self){
 MenuClose *c=self->context;
 if(!c||--c->refs)return;
 if(menu_closing==c->dialog)menu_closing=NULL;
 ((void(*)(void*))(gamebase+MENU_RELEASE))(c->period);
 free(c);
}
static void menu_function_delete(MenuFunction *self){menu_function_destroy(self);free(self);}
static void *menu_function_clone(MenuFunction *self){
 MenuFunction *copy=malloc(sizeof(*copy));
 if(copy){*copy=*self;copy->context->refs++;}
 return copy;
}
static void menu_function_copy(MenuFunction *self,MenuFunction *copy){*copy=*self;copy->context->refs++;}
static void menu_function_invoke(MenuFunction *self){
 MenuClose *c=self->context;
 if(c->called)return;
 c->called=1;
 if(menu_closing==c->dialog)menu_closing=NULL;
 if(node_parent(c->dialog)!=c->period||!node_parent(c->period))return;
 // Reset refresh can remove the dialog and its action during dispatch.
 // Native hide still touches this node after invoking us; defer destruction.
 menu_hold_frame(c->dialog);menu_hold_frame(c->period);
 // Free the lookup tag, not the node. Native RemoveSelf follows this callback.
 menu_tag(c->dialog,0);
 (void)menu_dispatch(c);
}
static void *menu_function_target(MenuFunction *self,void *type){(void)self;(void)type;return NULL;}
static const uintptr_t menu_function_vtable[]={
 (uintptr_t)menu_function_destroy,(uintptr_t)menu_function_delete,
 (uintptr_t)menu_function_clone,(uintptr_t)menu_function_copy,
 (uintptr_t)menu_function_destroy,(uintptr_t)menu_function_delete,
 (uintptr_t)menu_function_invoke,(uintptr_t)menu_function_target,
 (uintptr_t)menu_function_target
};
