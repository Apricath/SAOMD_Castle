"""Original-data checks for conservative AI traversal and profile isolation."""
import unittest
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.analysis.boss_ai_inventory import inspect, value


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(cfg.apk) as z:
            cls.ai = Data(z.read('assets/en/data/ai.bin'))
        cls.group = next(g for g in cls.ai.vector(cls.ai.root, 1)
                         if value(cls.ai, g, 0) == 1270001)

    def test_recon_special_mode_has_99_not_story_100(self):
        r = inspect(self.ai, self.group, 127000105, 17)
        self.assertIn(99, r['reachable_modes'])
        self.assertNotIn(100, r['reachable_modes'])
        self.assertEqual(r['mode_flags_6_7']['99'], {'6': 1, '7': 1})
        self.assertEqual(set(r['action_kind_7_rows']), {15, 16})

    def test_story_mode_is_a_distinct_branch(self):
        r = inspect(self.ai, self.group, 127000101, 11)
        self.assertIn(100, r['reachable_modes'])
        self.assertNotIn(99, r['reachable_modes'])
        self.assertFalse(r['action_kind_7_rows'])

    def test_other_gtacs_mode_does_not_inherit_unrelated_flags(self):
        r = inspect(self.ai, self.group, 127000104, 13)
        self.assertFalse(r['mode_flags_6_7'])
        self.assertFalse(r['action_kind_7_rows'])
        self.assertIn(14, r['reachable_modes'])

    def test_missing_start_mode_is_reported(self):
        r = inspect(self.ai, self.group, 127000105, 987654)
        self.assertIn(987654, r['missing_modes'])


if __name__ == '__main__':
    unittest.main()
