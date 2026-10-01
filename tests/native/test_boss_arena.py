"""Reject arena regressions and drift; preserve complete donor spawn behavior."""
import unittest
import flatbuffers
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.boss_arena import (
    STAGE, OLD_ENEMY, OLD_AI, ENEMY, AI, MODE, DONOR, BACKGROUND,
    patch, stages, assert_arena_pair)


def fixture(donor=False):
    b = flatbuffers.Builder(32)
    b.StartObject(0)
    b.Finish(b.EndObject())
    ed = ExactEditor(Data(bytes(b.Output())))
    spawn = ed.table({0:(1,4),1:(1,1),5:(AI if donor else OLD_AI,4),
                      6:(MODE if donor else 1,4),7:(ENEMY if donor else OLD_ENEMY,4),
                      9:(4703011 if donor else 12345,4),13:(100,4),
                      19:(987654,4)})
    target = ed.table({0:(DONOR if donor else STAGE,4),2:(BACKGROUND,4)},
                      {9:ed.vector([spawn])})
    other = ed.table({0:(123,4)}, {9:ed.vector([spawn])})
    group = ed.table({0:(1,4)}, {1:ed.vector([target,other])})
    return ed.finish(ed.table({}, {1:ed.vector([group])}))


class BossArena(unittest.TestCase):
    def test_preserves_other_stage_and_complete_donor(self):
        raw, donor = fixture(), fixture(True)
        new = Data(patch(raw, donor))
        old = Data(raw)
        self.assertEqual(stages(new)[123], stages(old)[123] + len(new.raw)-len(raw))
        s = new.vector(stages(new)[STAGE],9)[0]
        self.assertEqual([new.number(s,f) for f in (7,5,6,9,19)],
                         [ENEMY,AI,MODE,4703011,987654])

    def test_wrong_identity_or_waiting_donor_is_rejected(self):
        raw, donor = fixture(), fixture(True)
        with self.assertRaises(AssertionError):
            patch(patch(raw,donor),donor)
        d = Data(donor)
        p = d.vector(stages(d)[DONOR],9)[0]
        ed = ExactEditor(d)
        spawn = ed.clone(p, changes={15:(1,4)})
        stage = ed.clone(stages(d)[DONOR],(9,),refs={9:ed.vector([spawn])})
        group = ed.table({0:(1,4)},{1:ed.vector([stage])})
        waiting = ed.finish(ed.table({},{1:ed.vector([group])}))
        with self.assertRaises(AssertionError):
            patch(raw,waiting)

    def test_known_bad_pair_cannot_bypass_guard(self):
        with self.assertRaises(AssertionError):
            assert_arena_pair(12400,BACKGROUND)
        assert_arena_pair(30100,BACKGROUND)
        assert_arena_pair(12400,202902)


if __name__ == '__main__':
    unittest.main()
