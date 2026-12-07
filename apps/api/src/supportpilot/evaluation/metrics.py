"""Classification metrics. Pure functions over expected and predicted labels.

Definitions:

- A **missing prediction** (`None`) is a case where the provider failed or returned output that
  broke the contract. It counts as wrong: a false negative for the expected label, and a false
  positive for no label. Missing predictions get their own confusion-matrix column, `(none)`.
- **Precision** = TP / (TP + FP); **recall** = TP / (TP + FN); **F1** = 2PR / (P + R).
  When a denominator is 0 the value is 0.0 (never undefined), as in scikit-learn's
  `zero_division=0`.
- **Accuracy** = exact matches / all cases (missing predictions included).
- **Macro-F1** = unweighted mean of per-label F1 over the labels that occur in the expected data
  (support > 0). Labels that are only predicted, never expected, are reported per label but
  don't enter the mean, so a tiny dataset isn't penalised for labels it doesn't contain.
- **Urgent recall** = urgent cases predicted urgent / urgent cases. A missing prediction on an
  urgent case is a miss. `None` when the data has no urgent cases.
"""

from collections.abc import Sequence
from dataclasses import dataclass

NO_PREDICTION = "(none)"


@dataclass(frozen=True)
class LabelScore:
    label: str
    precision: float
    recall: float
    f1: float
    support: int  # how often the label is expected
    predicted: int  # how often the label is predicted


@dataclass(frozen=True)
class ClassificationReport:
    accuracy: float
    macro_f1: float
    per_label: tuple[LabelScore, ...]
    confusion: dict[str, dict[str, int]]  # expected label -> predicted label (or "(none)") -> count
    total: int
    missing: int


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def classification_report(
    expected: Sequence[str], predicted: Sequence[str | None], labels: Sequence[str]
) -> ClassificationReport:
    """Per-label precision, recall and F1, accuracy, macro-F1 and a confusion matrix.

    `labels` fixes the order of the per-label rows and confusion matrix (e.g. taxonomy order).
    """
    if len(expected) != len(predicted):
        raise ValueError("expected and predicted must have the same length")
    unknown = set(expected) - set(labels)
    if unknown:
        raise ValueError(f"expected labels not in the label set: {sorted(unknown)}")

    columns = [*labels, NO_PREDICTION]
    confusion = {label: dict.fromkeys(columns, 0) for label in labels}
    for truth, guess in zip(expected, predicted, strict=True):
        column = guess if guess is not None else NO_PREDICTION
        if column not in confusion[truth]:
            raise ValueError(f"predicted label not in the label set: {guess}")
        confusion[truth][column] += 1

    scores = []
    for label in labels:
        true_positive = confusion[label][label]
        support = sum(confusion[label].values())
        predicted_count = sum(row[label] for row in confusion.values())
        precision = _ratio(true_positive, predicted_count)
        recall = _ratio(true_positive, support)
        f1 = _ratio(2 * true_positive, support + predicted_count)  # = 2PR/(P+R)
        scores.append(LabelScore(label, precision, recall, f1, support, predicted_count))

    present = [score.f1 for score in scores if score.support > 0]
    correct = sum(confusion[label][label] for label in labels)
    return ClassificationReport(
        accuracy=_ratio(correct, len(expected)),
        macro_f1=sum(present) / len(present) if present else 0.0,
        per_label=tuple(scores),
        confusion=confusion,
        total=len(expected),
        missing=sum(1 for guess in predicted if guess is None),
    )


@dataclass(frozen=True)
class BinaryScore:
    recall: float | None
    precision: float | None
    positives: int
    caught: int
    flagged: int


def binary_score(expected: Sequence[bool], predicted: Sequence[bool | None]) -> BinaryScore:
    """Recall and precision for one class (e.g. urgent). Missing predictions count as negative.

    Recall is `None` with no positive cases; precision is `None` when nothing was flagged.
    """
    if len(expected) != len(predicted):
        raise ValueError("expected and predicted must have the same length")
    positives = sum(expected)
    flagged = sum(1 for guess in predicted if guess)
    caught = sum(1 for truth, guess in zip(expected, predicted, strict=True) if truth and guess)
    return BinaryScore(
        recall=caught / positives if positives else None,
        precision=caught / flagged if flagged else None,
        positives=positives,
        caught=caught,
        flagged=flagged,
    )


def exact_match_rate(expected: Sequence[str | None], predicted: Sequence[str | None]) -> float:
    """Share of cases where the prediction equals the expected value (None == None counts)."""
    if len(expected) != len(predicted):
        raise ValueError("expected and predicted must have the same length")
    return _ratio(sum(1 for a, b in zip(expected, predicted, strict=True) if a == b), len(expected))
