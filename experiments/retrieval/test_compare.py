"""用合成样本验证候选筛选、回填和指标口径。"""

import unittest

from compare import score, select


class RetrievalTests(unittest.TestCase):
    def test_keep_rank_with_multiple_sources(self):
        ids = ["A#1", "A#2", "A#3", "B#1", "C#1"]
        self.assertEqual(select(ids, k=4), [0, 1, 3, 4])

    def test_fill_in_original_order(self):
        ids = ["A#1", "A#2", "A#3", "A#4", "B#1"]
        self.assertEqual(select(ids, k=4), [0, 1, 4, 2])

    def test_single_document(self):
        self.assertEqual(select(["A#1", "A#2", "A#3"]), [0, 1, 2])

    def test_document_hit_can_miss_section(self):
        row = {
            "gold": ["A#a", "A#b", "B#a"],
            "ids": ["A#1", "A#2", "B#1"],
            "matches": [["A#a"], ["A#a"], []],
        }
        counts = score(row, [0, 1, 2])
        self.assertEqual((counts["docs"], counts["expected"]), (2, 2))
        self.assertEqual((counts["sections"], counts["gold"]), (1, 3))
        self.assertEqual((counts["complete"], counts["all_sections"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
