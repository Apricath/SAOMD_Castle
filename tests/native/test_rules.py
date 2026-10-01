"""V4 rule isolation, freeze/rollback, migration and independent card limits."""
import ctypes as c
import struct
import unittest
from tests.native.test_scoring import Scoring, lib, Card, rules, Score, Result

class Rules(c.Structure):
    _fields_=[('revision',c.c_uint32),('ascension',c.c_uint32),('card_use',c.c_uint32),
              ('max_party',c.c_uint32),('person_enabled',c.c_uint32),('person_mask',c.c_uint32*4),
              ('job_enabled',c.c_uint32),('job_mask',c.c_uint32),('element_enabled',c.c_uint32),
              ('element_mask',c.c_uint32),('rarity_mask',c.c_uint32),('ability_mask',c.c_uint32),('forbid_healing',c.c_uint32)]
class Factors(c.Structure):
    _fields_=[(n,c.c_uint32) for n in ('enemy_hp','boss_hp','enemy_atk','initial_hp','initial_mp','mp_cap')]
class Facts(c.Structure):
    _fields_=[('known',c.c_uint32),('master_id',c.c_uint32),('person_mask',c.c_uint32*4),
              ('job',c.c_uint32),('element',c.c_uint32),('rarity',c.c_uint32),('ability_mask',c.c_uint32)]
class Resources(c.Structure):
    _fields_=[('hp',c.c_int32),('mp',c.c_int32)]
lib.castle_rules_default.restype=Rules
lib.castle_rules.argtypes=[c.c_void_p,c.c_uint32];lib.castle_rules.restype=Rules
lib.castle_active_rules.argtypes=[c.c_void_p];lib.castle_active_rules.restype=Rules
lib.castle_set_rules.argtypes=[c.c_void_p,c.c_uint32,c.POINTER(Rules)]
lib.castle_can_change_rules.argtypes=[c.c_void_p,c.c_uint32]
lib.castle_rules_factors.argtypes=[c.POINTER(Rules)];lib.castle_rules_factors.restype=Factors
lib.castle_rules_card.argtypes=[c.POINTER(Rules),c.POINTER(Facts)]
lib.castle_scale_value.argtypes=[c.c_int32,c.c_uint32,c.c_int];lib.castle_scale_value.restype=c.c_int32
lib.castle_initial_resources.argtypes=[c.POINTER(Rules),c.c_int32,c.c_int32];lib.castle_initial_resources.restype=Resources
lib.castle_begin_checked.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32,c.POINTER(Card),c.POINTER(Facts),c.c_uint32,c.c_uint32,c.POINTER(c.c_uint32)]

class RulesState(Scoring):
    def default(self):return lib.castle_rules_default()
    def save_rules(self,r,event=485601):return lib.castle_set_rules(self.e,event,c.byref(r))
    def test_resources_use_current_value_and_mp_cap(self):
        r=self.default();r.ascension=6
        v=lib.castle_initial_resources(c.byref(r),875,399)
        self.assertEqual((v.hp,v.mp),(437,120))
        v=lib.castle_initial_resources(c.byref(r),1,1)
        self.assertEqual((v.hp,v.mp),(1,0))
        v=lib.castle_initial_resources(c.byref(r),0,80)
        self.assertEqual((v.hp,v.mp),(0,40))
        r.ascension=0;v=lib.castle_initial_resources(c.byref(r),875,399)
        self.assertEqual((v.hp,v.mp),(875,399))
    def test_factors_replace_same_stat(self):
        r=self.default()
        expected=[(10000,10000,10000,10000,10000,0),(15000,12500,10000,10000,10000,0),
                  (15000,12500,10000,7500,10000,0),(15000,12500,10000,7500,5000,0),
                  (20000,15000,10000,7500,5000,0),(20000,15000,10000,5000,5000,0),
                  (20000,15000,10000,5000,5000,120),(20000,15000,15000,5000,5000,120)]
        for level,values in enumerate(expected):
            r.ascension=level;f=lib.castle_rules_factors(c.byref(r))
            self.assertEqual(tuple(getattr(f,k) for k,_ in Factors._fields_),values)
        self.assertEqual(lib.castle_scale_value(2147483647,20000,1),2147483647)
        self.assertEqual(lib.castle_scale_value(1,5000,1),1)
        self.assertEqual(lib.castle_scale_value(0,5000,1),0)
    def test_freeze_retreat_section_reset_and_full_reset(self):
        r=self.default();r.ascension=7
        self.assertEqual(self.save_rules(r),0)
        self.assertEqual(self.begin(),0)
        self.assertEqual(lib.castle_active_rules(self.e).ascension,7)
        self.assertEqual(self.finish(),0)
        self.assertEqual(lib.castle_reset(self.e,485601,4856001),0)
        self.assertEqual(self.save_rules(self.default()),8)
        self.reload();self.assertEqual(lib.castle_rules(self.e,485601).ascension,7)
        self.assertEqual(lib.castle_rules(self.e,485101).ascension,0)
        self.assertEqual(lib.castle_reset_all(self.e,485601),0)
        self.assertEqual(self.save_rules(self.default()),0)
    def test_failed_writes_do_not_change_rules_or_attempt(self):
        r=self.default();self.assertEqual(self.save_rules(r),0);before=self.saved
        self.fail=True;r.ascension=7;self.assertEqual(self.save_rules(r),5)
        self.assertEqual(lib.castle_rules(self.e,485601).ascension,0)
        self.assertEqual(self.begin(),5)
        self.assertEqual(lib.castle_can_change_rules(self.e,485601),1)
        self.assertEqual(self.saved,before)
    def test_tag_rejection_does_not_consume_or_freeze(self):
        r=self.default();r.max_party=2;self.assertEqual(self.save_rules(r),0)
        self.assertEqual(self.begin(),10)
        self.assertEqual(self.status(),(0,0))
        self.assertEqual(lib.castle_can_change_rules(self.e,485601),1)
        r.job_enabled=1;r.job_mask=0;self.assertEqual(self.save_rules(r),9)
    def test_solo_party_rejection_preserves_save_and_single_entry_works(self):
        r=self.default();r.max_party=1;self.assertEqual(self.save_rules(r),0);before=self.saved
        self.assertEqual(self.begin(party=(Card(111,1),Card(112,1))),10)
        self.assertEqual(self.saved,before)
        self.assertEqual(lib.castle_can_change_rules(self.e,485601),1)
        self.assertEqual(self.status(Card(111,1)),(0,0))
        self.assertEqual(self.begin(party=(Card(111,1),)),0)
        self.reload();self.assertEqual(lib.castle_active_rules(self.e).max_party,1)
        self.assertEqual(self.status(Card(111,1)),(1,0))
        self.assertEqual(lib.castle_can_change_rules(self.e,485601),0)
    def test_once_per_tower_survives_section_replay(self):
        r=self.default();r.card_use=2;self.assertEqual(self.save_rules(r),0)
        self.assertEqual(self.begin(party=(Card(111,2),)),0);self.assertEqual(self.finish(),0)
        self.assertEqual(lib.castle_reset(self.e,485601,4856001),0)
        self.assertEqual(self.begin(2,party=(Card(111,2),)),4)
        self.assertEqual(self.status(Card(111,2),4856010),(1,0))
        self.assertEqual(self.begin(2,party=(Card(111,3),)),0)
        self.assertEqual(self.finish(2),0);self.reload()
        self.assertEqual(self.status(Card(111,2),4856010),(1,0))
        self.assertEqual(lib.castle_reset_all(self.e,485601),0)
        self.assertEqual(self.begin(3,party=(Card(111,2),)),0)
    def test_v3_migration_preserves_scores_and_conservative_freeze(self):
        self.begin();self.finish_score(20)
        header=9*4+3*8+60*4+c.sizeof(Result)+len(rules)*c.sizeof(Score)
        extra=12*(12+c.sizeof(Rules))+c.sizeof(Rules)
        legacy=bytearray(self.saved[:header]+self.saved[header+extra:]);struct.pack_into('<I',legacy,4,3)
        self.saved=bytes(legacy);self.reload()
        self.assertEqual(lib.castle_can_change_rules(self.e,485601),0)
        self.assertEqual(lib.castle_can_change_rules(self.e,485101),1)
        self.assertEqual(lib.castle_rules(self.e,485601).ascension,0)
        self.assertEqual(self.score(4856001).trophies,7)
        self.assertEqual(lib.castle_recover(self.e),0)
        self.assertEqual(struct.unpack_from('<I',self.saved,4)[0],4)
    def test_filter_union_intersection_unknown_and_evolved_rarity(self):
        r=self.default();r.person_enabled=1;r.person_mask[0]=6;r.job_enabled=1;r.job_mask=(1<<6)|(1<<11)
        r.element_enabled=1;r.element_mask=(1<<2)|(1<<3);r.rarity_mask=1<<6;r.ability_mask=8
        f=Facts();f.known=31;f.person_mask[0]=2;f.job=6;f.element=3;f.rarity=5
        self.assertEqual(lib.castle_rules_card(c.byref(r),c.byref(f)),0)
        f.job=9;self.assertEqual(lib.castle_rules_card(c.byref(r),c.byref(f)),4)
        f.job=11;f.rarity=6;self.assertEqual(lib.castle_rules_card(c.byref(r),c.byref(f)),16)
        f.rarity=5;f.known &= ~16;self.assertEqual(lib.castle_rules_card(c.byref(r),c.byref(f)),1)
        f.known=31;f.ability_mask=8;self.assertEqual(lib.castle_rules_card(c.byref(r),c.byref(f)),32)

if __name__=='__main__':unittest.main(defaultTest='RulesState')
