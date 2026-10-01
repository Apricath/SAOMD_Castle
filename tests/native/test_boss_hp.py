import unittest
from tools.build.data.boss_hp import hp_ceiling, balanced_rows


class BossHP(unittest.TestCase):
    def test_level_and_multi_boss_budget(self):
        self.assertLess(hp_ceiling(70),hp_ceiling(110))
        self.assertEqual(hp_ceiling(110),45000000)
        self.assertLessEqual(hp_ceiling(120,3)*3,hp_ceiling(120))

    def test_79_target_and_preserved_other_stats(self):
        rows=[[101,10,210526510,*range(29)],[301,10,723678893,*range(29)]]
        after=balanced_rows(rows,110,1,True)
        self.assertEqual(after[0][2],42105302)
        self.assertEqual(after[1][2],45000000)
        self.assertEqual(rows[0][2],210526510)
        for a,b in zip(rows,after):self.assertEqual(a[:2]+a[3:],b[:2]+b[3:])

    def test_no_increase_and_single_bar_boss(self):
        rows=[[1,0,900000,*([7]*29)]]
        self.assertEqual(balanced_rows(rows,100,1),rows)
        self.assertEqual(balanced_rows(rows,100,1,True)[0][2],180000)


if __name__=='__main__':unittest.main()
