"""Regression checks using original AI resources and minimal stage fixtures."""
import unittest
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.boss_ai import TARGETS, build_ai, patch_stages
from tools.build.validate_boss_ai import validate


def stage_fixture():
    # A valid empty root, then four target stages and one unrelated stage.
    import flatbuffers
    b = flatbuffers.Builder(32)
    b.StartObject(0)
    root = b.EndObject()
    b.Finish(root)
    ed = ExactEditor(Data(bytes(b.Output())))
    rows = []
    for sid, (enemy, ai, mode, _) in [*TARGETS.items(), (123, (2100049, 210000106, 29, 0))]:
        spawn = ed.table({1: (1, 1), 5: (ai, 4), 6: (mode, 4), 7: (enemy, 4)})
        rows.append(ed.table({0: (sid, 4)}, {9: ed.vector([spawn])}))
    group = ed.table({0: (1, 4)}, {1: ed.vector(rows)})
    return ed.finish(ed.table({}, {1: ed.vector([group])}))


class BossAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(cfg.apk) as z:
            cls.original = z.read('assets/en/data/ai.bin')
        cls.ai, cls.audit = build_ai(cls.original)
        cls.stage = stage_fixture()

    def test_profiles_and_original_graph(self):
        validate(self.original, self.ai, patch_stages(self.stage))

    def test_only_ai_references_change(self):
        d = Data(self.stage)
        allowed = set()
        for g in d.vector(d.root, 1):
            for t in d.vector(g, 1):
                if d.number(t, 0) in TARGETS:
                    s = d.vector(t, 9)[0]
                    for f in (5, 6):
                        at = d.fields(s)[f]
                        allowed.update(range(at, at+4))
        patched = patch_stages(self.stage)
        self.assertEqual(len(patched), len(self.stage))
        changed = {i for i, (a, b) in enumerate(zip(self.stage, patched)) if a != b}
        self.assertTrue(changed and changed <= allowed)

    def test_refuse_unexpected_donor_and_double_patch(self):
        with self.assertRaises(AssertionError):
            patch_stages(patch_stages(self.stage))

    def test_validator_rejects_old_spawn_references(self):
        with self.assertRaises(AssertionError):
            validate(self.original, self.ai, self.stage)

    def test_preservation_guard_detects_original_corruption(self):
        corrupted = bytearray(self.ai)
        corrupted[-1] ^= 1
        with self.assertRaises(AssertionError):
            validate(self.original, bytes(corrupted), patch_stages(self.stage))


if __name__ == '__main__':
    unittest.main()
