import unittest

import numpy as np

from src.exp018.stage2 import auc, one, recall_threshold, truth


class Stage2Test(unittest.TestCase):
    def test_threshold_keeps_at_least_the_recall(self):
        pos = np.arange(8.0)
        cut = recall_threshold(pos)
        self.assertGreaterEqual((pos >= cut).mean(), 0.9)
        self.assertEqual(recall_threshold(np.arange(10.0)), 1.0)

    def test_auc_counts_ties_as_half(self):
        self.assertEqual(auc(np.array([1.0, 0.0]), np.array([0.0])), 0.75)

    def test_truth_definitions(self):
        match, bare, rfi = {"kind": "psr_new_source", "tab": "known_pulsars"}, {"kind": "psr_unmatched_known", "tab": "known_pulsars"}, {"kind": "rfi_new_night", "tab": "rfi"}
        self.assertEqual(truth(match, "n", "tab"), "pulsar")
        self.assertIsNone(truth(match, "n", "agree"))
        self.assertIsNone(truth(bare, "p", "tab"))
        self.assertEqual(truth(bare, "p", "blind"), "pulsar")
        self.assertEqual(truth(rfi, "n", "agree"), "rfi")
        self.assertIsNone(truth(rfi, "u", "agree"))

    def test_one(self):
        s = np.array([3.0, 2.0, 1.0, 0.0])
        pos = np.array([True, True, False, False])
        r = one(s, pos, ~pos, np.array([True, False, False, False]))
        self.assertEqual((r["auc"], r["false_positives_at_90_recall"], r["new_source_pulsars_above_95th_pct"]), (1.0, 0, 1))


if __name__ == "__main__":
    unittest.main()
