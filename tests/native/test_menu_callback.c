// Exercise the actual callback adapter with native-style clone/destruction.
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
static unsigned released,dispatched,tagged;
static void *parent_dialog=(void*)2,*parent_period=(void*)3;
static void release_node(void *p){assert(p==(void*)2);released++;}
static uintptr_t gamebase;
#define MENU_RELEASE ((uintptr_t)release_node)
static void *node_parent(void *p){return p==(void*)1?parent_dialog:parent_period;}
static void menu_tag(void *p,unsigned tag){assert(p==(void*)1&&tag==0);tagged++;}
static void menu_hold_frame(void *p){assert(p==(void*)1||p==(void*)2);}
#include "castle/menu_callback.h"
static int menu_dispatch(MenuClose *c){assert(c->event==485601);dispatched++;return 1;}
static MenuClose *context(void){
 MenuClose *c=calloc(1,sizeof(*c));assert(c);c->refs=1;c->dialog=(void*)1;c->period=(void*)2;c->event=485601;menu_closing=c->dialog;return c;
}
int main(void){
 MenuFunction source={menu_function_vtable,context()},small;
 MenuFunction *copy=menu_function_clone(&source);assert(copy);
 menu_function_copy(copy,&small);assert(source.context->refs==3);
 menu_function_destroy(&source);menu_function_delete(copy);
 assert(released==0&&menu_closing==(void*)1);
 menu_function_invoke(&small);menu_function_invoke(&small);
 assert(dispatched==1&&tagged==1&&!menu_closing);
 menu_function_destroy(&small);assert(released==1);
 source.context=context();copy=menu_function_clone(&source);
 menu_function_destroy(&source);menu_function_delete(copy);
 assert(released==2&&dispatched==1&&!menu_closing); // animation cancelled
 source.context=context();parent_period=NULL;
 menu_function_invoke(&source);menu_function_destroy(&source);
 assert(released==3&&dispatched==1&&tagged==1&&!menu_closing);
 puts("PASS: callback cloning, one-shot dispatch, cancellation, detached scene, ownership");
 return 0;
}
