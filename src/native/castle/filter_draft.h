// Independent selector transaction. Ordinary team Filter preferences are never
// read or written; confirmation only merges this category into the parent draft.
typedef struct {unsigned key;CastleRules value;} CastleFilterDraft;
static void castle_filter_begin(CastleFilterDraft *d,unsigned key,const CastleRules *r){d->key=key;d->value=*r;}
static unsigned castle_filter_size(unsigned key){switch(key){case 1:return 29;case 2:return 11;case 3:return 7;case 4:return 6;case 7:return 20;default:return 0;}}
static unsigned castle_filter_count(const CastleFilterDraft*d){return castle_filter_size(d->key);}
static int castle_filter_allow(const CastleFilterDraft*d){return d->key>=1&&d->key<=3;}
static uint32_t *castle_filter_mask(CastleFilterDraft*d){
 switch(d->key){case 1:return &d->value.person_mask[0];case 2:return &d->value.job_mask;case 3:return &d->value.element_mask;case 4:return &d->value.rarity_mask;default:return &d->value.ability_mask;}
}
static int castle_filter_enabled(const CastleFilterDraft*d){switch(d->key){case 1:return d->value.person_enabled;case 2:return d->value.job_enabled;case 3:return d->value.element_enabled;default:return 1;}}
static void castle_filter_enable(CastleFilterDraft*d){switch(d->key){case 1:d->value.person_enabled^=1;break;case 2:d->value.job_enabled^=1;break;case 3:d->value.element_enabled^=1;break;}}
static int castle_filter_selected(const CastleFilterDraft*d,unsigned i){
 if(i>=castle_filter_count(d))return 0;
 CastleFilterDraft copy=*d;return (*castle_filter_mask(&copy)>>(i+(d->key!=1)))&1;
}
static void castle_filter_toggle(CastleFilterDraft*d,unsigned i){
 if(i>=castle_filter_count(d))return;
 *castle_filter_mask(d)^=1u<<(i+(d->key!=1));
}
static void castle_filter_all(CastleFilterDraft*d,int on){
 unsigned n=castle_filter_count(d);if(!n)return;
 *castle_filter_mask(d)=on?((1u<<n)-1)<<(d->key!=1):0;
}
static int castle_filter_valid(const CastleFilterDraft*d){CastleFilterDraft copy=*d;return castle_filter_count(d)&&(!castle_filter_allow(d)||!castle_filter_enabled(d)||*castle_filter_mask(&copy));}
static int castle_filter_apply(const CastleFilterDraft*d,CastleRules*r){
 if(!castle_filter_valid(d))return 0;
 if(d->key==1){r->person_enabled=d->value.person_enabled;memcpy(r->person_mask,d->value.person_mask,sizeof(r->person_mask));}
 else if(d->key==2){r->job_enabled=d->value.job_enabled;r->job_mask=d->value.job_mask;}
 else if(d->key==3){r->element_enabled=d->value.element_enabled;r->element_mask=d->value.element_mask;}
 else if(d->key==4)r->rarity_mask=d->value.rarity_mask;
 else r->ability_mask=d->value.ability_mask;
 return 1;
}
