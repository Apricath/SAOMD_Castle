#include "castle/filter_draft.h"
#define FILTER_TAG (MENU_TAG+0x100)
static CastleFilterDraft filter_draft;
static const char *filter_name(unsigned key){switch(key){case 1:return "Allowed people";case 2:return "Allowed weapons";case 3:return "Allowed attributes";case 4:return "Banned current rarity";default:return "Banned abilities";}}
static const char *filter_path(unsigned key){switch(key){case 1:return "ui/quest/castle_filter_people.csb";case 2:return "ui/quest/castle_filter_weapons.csb";case 3:return "ui/quest/castle_filter_attributes.csb";case 4:return "ui/quest/castle_filter_rarity.csb";default:return "ui/quest/castle_filter_ability.csb";}}
static void filter_labels(void *dialog,unsigned event){
 int locked=!castle_can_change_rules(engine,event);char name[64],status[192];unsigned selected=0;
 for(unsigned i=0;i<castle_filter_count(&filter_draft);i++){
  int on=castle_filter_selected(&filter_draft,i);selected+=on;
  snprintf(name,sizeof(name),"castle_filter_selected_%u",i);menu_visible(menu_find(dialog,name),on);
 }
 int allow=castle_filter_allow(&filter_draft);
 snprintf(status,sizeof(status),"%s: %u / %u selected%s",filter_name(filter_draft.key),selected,castle_filter_count(&filter_draft),locked?" - LOCKED":"");
 menu_text(menu_find(dialog,"castle_filter_status"),status);
 menu_text(menu_find(dialog,"castle_filter_enable_label"),castle_filter_enabled(&filter_draft)?"Restriction: ON":"Restriction: OFF");
 menu_visible(menu_find(dialog,"castle_filter_enable"),allow&&!locked);
 menu_visible(menu_find(dialog,"castle_filter_all"),!locked);
 menu_visible(menu_find(dialog,"castle_filter_none"),!locked);
 menu_text(menu_find(dialog,"castle_filter_hint"),locked?"This tower has started.\nFull tower reset unlocks editing.":
  !castle_filter_valid(&filter_draft)?"Select at least one category,\nor turn the restriction OFF.":
  allow&&!castle_filter_enabled(&filter_draft)?"Restriction OFF: this category is unrestricted.\nSelected choices are remembered.":
  allow?"Selected = ALLOWED to enter.\nUnselected categories cannot enter.":filter_draft.key==4?"Selected current star ratings = BANNED.\nA matching current rarity excludes a card.":"Selected = BANNED from entry.\nAny matching ability excludes a card.");
}
static int filter_click(void *dialog,unsigned event,unsigned tag){
 if(tag<FILTER_TAG||tag>FILTER_TAG+0x42)return 0;
 if(!engine||state_error||active_request||!castle_can_change_rules(engine,event))return 1;
 unsigned item=tag-FILTER_TAG;
 if(item<castle_filter_count(&filter_draft))castle_filter_toggle(&filter_draft,item);
 else if(item==0x40)castle_filter_all(&filter_draft,1);
 else if(item==0x41)castle_filter_all(&filter_draft,0);
 else if(item==0x42&&castle_filter_allow(&filter_draft))castle_filter_enable(&filter_draft);
 else return 1;
 menu_sound(0);filter_labels(dialog,event);return 1;
}
