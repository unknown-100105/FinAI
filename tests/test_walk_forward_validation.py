import unittest

from trading_intelligence.validation import expanding_window_folds, reserve_final_holdout


class WalkForwardSplitTests(unittest.TestCase):
    def test_expanding_folds_are_ordered_and_embargoed(self):
        folds = expanding_window_folds(
            100, folds=3, min_train_size=40, validation_size=10, embargo=2
        )
        self.assertEqual(len(folds), 3)
        for fold in folds:
            self.assertEqual(fold.train_start, 0)
            self.assertLess(fold.train_end, fold.validation_start)
            self.assertEqual(fold.validation_start - fold.train_end, 2)
            self.assertEqual(len(fold.validation_indices), 10)
        self.assertGreater(folds[1].train_end, folds[0].train_end)
        self.assertGreater(folds[2].train_end, folds[1].train_end)

    def test_default_validation_size_leaves_only_remainder_unused(self):
        folds = expanding_window_folds(
            103, folds=3, min_train_size=40, embargo=1
        )
        self.assertEqual([len(f.validation_indices) for f in folds], [20, 20, 20])
        self.assertEqual(folds[-1].validation_end, 102)

    def test_final_holdout_is_a_disjoint_contiguous_suffix(self):
        research, holdout = reserve_final_holdout(
            100, holdout_size=20, minimum_research_size=50
        )
        self.assertEqual((research.start, research.stop), (0, 80))
        self.assertEqual((holdout.start, holdout.stop), (80, 100))

    def test_rejects_bool_and_insufficient_data(self):
        with self.assertRaises(ValueError):
            expanding_window_folds(True, folds=2, min_train_size=5)
        with self.assertRaises(ValueError):
            expanding_window_folds(20, folds=3, min_train_size=10, validation_size=4, embargo=1)
        with self.assertRaises(ValueError):
            reserve_final_holdout(20, holdout_size=10, minimum_research_size=10)


if __name__ == "__main__":
    unittest.main()
