import unittest

from trading_intelligence.evaluation import evaluate_final_holdout, evaluate_walk_forward


class ChronologicalEvaluationTests(unittest.TestCase):
    def test_walk_forward_callback_receives_only_prior_train_and_next_block(self):
        seen = []

        def evaluator(train, validation):
            seen.append((train, validation))
            return {"score": sum(validation) / len(validation)}

        result = evaluate_walk_forward(
            tuple(range(100)), evaluator, folds=3,
            min_train_size=40, validation_size=10, embargo=2,
        )
        self.assertEqual(result["status"], "RESEARCH_ONLY")
        self.assertFalse(result["holdout_evaluated"])
        self.assertEqual(seen[0], (tuple(range(40)), tuple(range(42, 52))))
        self.assertEqual(seen[1][0], tuple(range(52)))
        self.assertEqual(seen[1][1], tuple(range(54, 64)))
        self.assertEqual(result["summary"]["score"]["valid_fold_count"], 3)

    def test_fold_metric_summary_is_unweighted_mean_and_population_stddev(self):
        scores = iter((1.0, 3.0))
        result = evaluate_walk_forward(
            tuple(range(30)), lambda train, valid: {"score": next(scores)},
            folds=2, min_train_size=10, validation_size=5,
        )
        self.assertEqual(result["summary"]["score"]["mean"], 2.0)
        self.assertEqual(result["summary"]["score"]["population_stddev"], 1.0)

    def test_null_metric_is_not_replaced_with_zero(self):
        result = evaluate_walk_forward(
            tuple(range(30)), lambda train, valid: {"profit_factor": None},
            folds=2, min_train_size=10, validation_size=5,
        )
        self.assertIsNone(result["summary"]["profit_factor"]["mean"])
        self.assertEqual(result["summary"]["profit_factor"]["valid_fold_count"], 0)

    def test_final_holdout_is_a_separate_explicit_call(self):
        seen = []
        result = evaluate_final_holdout(
            tuple(range(100)),
            lambda research, holdout: seen.append((research, holdout)) or {
                "mean": sum(holdout) / len(holdout)
            },
            holdout_size=20, minimum_research_size=50,
        )
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], tuple(range(80)))
        self.assertEqual(seen[0][1], tuple(range(80, 100)))
        self.assertEqual(result["status"], "HOLDOUT_EVALUATED_NOT_CERTIFIED")
        self.assertEqual(result["holdout_count"], 20)

    def test_rejects_nonfinite_boolean_and_inconsistent_metrics(self):
        with self.assertRaises(ValueError):
            evaluate_walk_forward(
                tuple(range(30)), lambda train, valid: {"score": float("inf")},
                folds=2, min_train_size=10, validation_size=5,
            )
        with self.assertRaises(ValueError):
            evaluate_walk_forward(
                tuple(range(30)), lambda train, valid: {"score": True},
                folds=2, min_train_size=10, validation_size=5,
            )
        calls = iter(({"score": 1.0}, {"other": 2.0}))
        with self.assertRaises(ValueError):
            evaluate_walk_forward(
                tuple(range(30)), lambda train, valid: next(calls),
                folds=2, min_train_size=10, validation_size=5,
            )


    def test_purge_bars_are_excluded_in_addition_to_embargo(self):
        result = evaluate_walk_forward(
            tuple(range(100)), lambda train, valid: {"score": float(len(train))},
            folds=2, min_train_size=30, validation_size=10,
            embargo=2, purge_bars=3,
        )
        first = result["folds"][0]
        self.assertEqual(first["train_end"], 30)
        self.assertEqual(first["validation_start"], 35)
        self.assertEqual(first["validation_end"], 45)
        self.assertEqual(first["excluded_range"], [30, 35])
        self.assertEqual(first["embargo_bars"], 2)
        self.assertEqual(first["purge_bars"], 3)
        self.assertEqual(result["effective_gap_bars"], 5)
        self.assertEqual(result["purge_bars"], 3)

    def test_final_holdout_purges_trailing_research_label_window(self):
        seen = []
        result = evaluate_final_holdout(
            tuple(range(100)),
            lambda research, holdout: seen.append((research, holdout)) or {"score": 1.0},
            holdout_size=20, minimum_research_size=50, purge_bars=5,
        )
        self.assertEqual(seen[0][0], tuple(range(75)))
        self.assertEqual(seen[0][1], tuple(range(80, 100)))
        self.assertEqual(result["purged_range"], [75, 80])
        self.assertEqual(result["research_count"], 75)

    def test_evaluator_mutation_cannot_change_source_or_later_fold_inputs(self):
        observations = [{"value": index} for index in range(100)]
        first_values = []

        def mutating_evaluator(train, validation):
            first_values.append(train[0]["value"])
            train[0]["value"] = -1
            validation[0]["value"] = -2
            return {"score": 1.0}

        evaluate_walk_forward(
            observations, mutating_evaluator, folds=2,
            min_train_size=30, validation_size=10,
        )
        self.assertEqual(observations[0]["value"], 0)
        self.assertEqual(observations[30]["value"], 30)
        self.assertEqual(first_values, [0, 0])

    def test_final_holdout_evaluator_mutation_cannot_change_source(self):
        observations = [{"value": index} for index in range(100)]

        def mutating_evaluator(research, holdout):
            research[0]["value"] = -1
            holdout[0]["value"] = -2
            return {"score": 1.0}

        evaluate_final_holdout(
            observations, mutating_evaluator, holdout_size=20,
            minimum_research_size=50,
        )
        self.assertEqual(observations[0]["value"], 0)
        self.assertEqual(observations[80]["value"], 80)

    def test_negative_or_boolean_purge_is_rejected(self):
        for value in (-1, True):
            with self.assertRaises(ValueError):
                evaluate_walk_forward(
                    tuple(range(50)), lambda train, valid: {"score": 1.0},
                    folds=2, min_train_size=10, validation_size=5,
                    purge_bars=value,
                )
            with self.assertRaises(ValueError):
                evaluate_final_holdout(
                    tuple(range(50)), lambda research, holdout: {"score": 1.0},
                    holdout_size=10, minimum_research_size=20, purge_bars=value,
                )

if __name__ == "__main__":
    unittest.main()
