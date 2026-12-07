"""Metric calculations (definitions in supportpilot/evaluation/metrics.py)."""

import pytest

from supportpilot.evaluation.metrics import (
    NO_PREDICTION,
    binary_score,
    classification_report,
    exact_match_rate,
    percentile,
    reliability,
)

LABELS = ["a", "b", "c"]


def scores(report):
    return {s.label: s for s in report.per_label}


def test_perfect_predictions() -> None:
    report = classification_report(["a", "b", "c"], ["a", "b", "c"], LABELS)
    assert report.accuracy == 1.0
    assert report.macro_f1 == 1.0
    assert all(s.precision == s.recall == s.f1 == 1.0 for s in report.per_label)


def test_hand_computed_example() -> None:
    # expected: a a a b b c ; predicted: a a b b c c
    report = classification_report(list("aaabbc"), list("aabbcc"), LABELS)
    s = scores(report)
    # a: TP 2, FP 0, FN 1 -> P 1, R 2/3, F1 0.8
    assert s["a"].precision == 1.0
    assert s["a"].recall == pytest.approx(2 / 3)
    assert s["a"].f1 == pytest.approx(0.8)
    # b: TP 1, FP 1, FN 1 -> P 0.5, R 0.5, F1 0.5
    assert (s["b"].precision, s["b"].recall, s["b"].f1) == (0.5, 0.5, 0.5)
    # c: TP 1, FP 1, FN 0 -> P 0.5, R 1, F1 2/3
    assert s["c"].f1 == pytest.approx(2 / 3)
    assert report.accuracy == pytest.approx(4 / 6)
    assert report.macro_f1 == pytest.approx((0.8 + 0.5 + 2 / 3) / 3)


def test_confusion_matrix_rows_are_expected_columns_predicted() -> None:
    report = classification_report(list("aaabbc"), list("aabbcc"), LABELS)
    assert report.confusion["a"] == {"a": 2, "b": 1, "c": 0, NO_PREDICTION: 0}
    assert report.confusion["b"] == {"a": 0, "b": 1, "c": 1, NO_PREDICTION: 0}


def test_missing_predictions_count_as_wrong_but_not_as_another_label() -> None:
    report = classification_report(["a", "a", "b"], ["a", None, "b"], LABELS)
    s = scores(report)
    assert report.missing == 1
    assert report.accuracy == pytest.approx(2 / 3)
    assert s["a"].recall == 0.5  # the missing case is a false negative for "a"
    assert s["a"].precision == 1.0  # ...and not a false positive for any label
    assert report.confusion["a"][NO_PREDICTION] == 1


def test_zero_division_is_zero_not_an_error() -> None:
    report = classification_report(["a", "a"], ["b", "b"], LABELS)
    s = scores(report)
    assert s["a"].precision == 0.0  # never predicted
    assert s["b"].recall == 0.0  # never expected
    assert s["a"].f1 == s["b"].f1 == 0.0


def test_macro_f1_only_averages_labels_that_are_expected() -> None:
    # "c" is never expected and never predicted; it must not drag the mean down.
    report = classification_report(["a", "b"], ["a", "b"], LABELS)
    assert report.macro_f1 == 1.0


def test_predicted_but_never_expected_labels_are_reported() -> None:
    report = classification_report(["a", "a"], ["a", "c"], LABELS)
    assert scores(report)["c"].predicted == 1
    assert scores(report)["c"].support == 0
    assert report.macro_f1 == pytest.approx(scores(report)["a"].f1)


@pytest.mark.parametrize(
    ("expected", "predicted"),
    [
        (["a"], ["a", "b"]),
        (["z"], ["a"]),
        (["a"], ["z"]),
    ],
)
def test_invalid_inputs_raise(expected, predicted) -> None:
    with pytest.raises(ValueError):
        classification_report(expected, predicted, LABELS)


def test_binary_score() -> None:
    score = binary_score([True, True, False, False], [True, False, True, False])
    assert (score.recall, score.precision) == (0.5, 0.5)
    assert (score.positives, score.caught, score.flagged) == (2, 1, 2)


def test_missing_prediction_on_a_positive_case_is_a_miss() -> None:
    score = binary_score([True, True], [True, None])
    assert score.recall == 0.5


def test_binary_score_without_positives_or_flags_is_none() -> None:
    score = binary_score([False, False], [False, None])
    assert score.recall is None
    assert score.precision is None


def test_exact_match_rate() -> None:
    assert exact_match_rate(["x", None, "y"], ["x", None, "z"]) == pytest.approx(2 / 3)
    assert exact_match_rate([], []) == 0.0


def test_percentile_is_nearest_rank() -> None:
    values = list(range(1, 51))  # 1..50
    assert percentile(values, 50) == 25
    assert percentile(values, 95) == 48  # the third-highest of 50
    assert percentile([7], 95) == 7
    assert percentile([], 50) is None


def test_reliability_counts_statuses_and_reported_tokens_only() -> None:
    class Usage:
        def __init__(self, i: int, o: int) -> None:
            self.input_tokens, self.output_tokens = i, o

    r = reliability(
        ["ok", "ok", "invalid_output", "unavailable"],
        [100, 300],
        [Usage(10, 2), None],  # one answered case reported no usage
    )
    assert (r.total, r.ok, r.invalid_output, r.unavailable) == (4, 2, 1, 1)
    assert r.invalid_output_rate == 0.25
    assert (r.usage_reported, r.input_tokens, r.output_tokens) == (1, 10, 2)


def test_reliability_without_usage_reports_none_rather_than_zero() -> None:
    r = reliability(["ok"], [100], [None])
    assert r.input_tokens is None
    assert r.usage_reported == 0
