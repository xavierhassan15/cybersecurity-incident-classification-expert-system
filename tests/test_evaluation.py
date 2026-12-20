"""Simple tests for evaluation.py (reads results_metrics.txt)."""

import os
import sys

# Allow importing project modules from the repo root regardless of how pytest is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from evaluation import (
    class_table_data,
    comparison_table_data,
    find_accuracy,
    format_percent,
    load_evaluation,
    parse_class_row,
)

# A small fake results file with the same layout train_model.py writes.
SAMPLE_TEXT = """Dataset used: 40,000 stratified rows from KDDTrain+ (125,973 total)
Accuracy (random 80/20 split): 0.9985

              precision    recall  f1-score   support

         DoS       1.00      1.00      1.00      2917
      Normal       1.00      1.00      1.00      4277

    accuracy                           1.00      7194
   macro avg       1.00      1.00      1.00      7194

Accuracy on separate KDDTest+ file: 0.7267
(lower because KDDTest+ has new attack types)

              precision    recall  f1-score   support

         DoS       0.92      1.00      0.96      5741
       Other       0.00      0.00      0.00      3750

    accuracy                           0.73     22544

Model comparison (same 40,000-row split, same two tests):
Model,Accuracy 80/20 split,Accuracy KDDTest+
Random Forest,0.9985,0.7267
Decision Tree,0.9962,0.7224
"""


def _write_results(tmp_path, text=SAMPLE_TEXT):
    """Write text to a temporary results file and return its path."""
    path = tmp_path / "results_metrics.txt"
    path.write_text(text)
    return str(path)


def test_find_accuracy_reads_both_numbers():
    """Both accuracy lines must be found and converted to floats."""
    assert find_accuracy(SAMPLE_TEXT, "Accuracy (random 80/20 split):") == 0.9985
    assert find_accuracy(SAMPLE_TEXT, "Accuracy on separate KDDTest+ file:") == 0.7267


def test_find_accuracy_missing_line_returns_none():
    """A missing line must give None, not a made-up number."""
    assert find_accuracy("nothing here", "Accuracy (random 80/20 split):") is None


def test_format_percent():
    """0.9985 must show as 99.85% and 0.7267 as 72.67%."""
    assert format_percent(0.9985) == "99.85%"
    assert format_percent(0.7267) == "72.67%"


def test_parse_class_row_accepts_class_rows_only():
    """Class rows parse; header, accuracy and average lines are skipped."""
    row = parse_class_row("         DoS       0.92      1.00      0.96      5741")
    assert row["class"] == "DoS" and row["support"] == 5741
    assert parse_class_row("              precision    recall  f1-score   support") is None
    assert parse_class_row("    accuracy                           0.73     22544") is None
    assert parse_class_row("   macro avg       1.00      1.00      1.00      7194") is None


def test_load_evaluation_splits_the_two_reports(tmp_path):
    """The 80/20 and KDDTest+ class rows must not be mixed together."""
    results = load_evaluation(_write_results(tmp_path))
    assert results["split_accuracy"] == 0.9985
    assert results["kddtest_accuracy"] == 0.7267
    assert [r["class"] for r in results["split_classes"]] == ["DoS", "Normal"]
    assert [r["class"] for r in results["kddtest_classes"]] == ["DoS", "Other"]
    assert results["unseen_rows"] == 3750


def test_comparison_table_marks_chosen_model(tmp_path):
    """The comparison table lists every model and marks Random Forest as chosen."""
    results = load_evaluation(_write_results(tmp_path))
    rows = comparison_table_data(results)
    assert len(rows) == 2
    assert rows[0]["Model"] == "Random Forest (chosen)"
    assert rows[0]["Accuracy (KDDTest+)"] == "72.67%"
    assert rows[1]["Model"] == "Decision Tree"


def test_class_table_data_formats_scores(tmp_path):
    """Per-class scores are shown with two decimals."""
    results = load_evaluation(_write_results(tmp_path))
    rows = class_table_data(results["kddtest_classes"])
    assert rows[0] == {"Class": "DoS", "Precision": "0.92", "Recall": "1.00",
                       "F1-score": "0.96", "Rows tested": 5741}


def test_load_evaluation_missing_file_returns_none(tmp_path):
    """No results file means None (the tab then shows a friendly notice)."""
    assert load_evaluation(str(tmp_path / "does_not_exist.txt")) is None


def test_load_evaluation_needs_both_accuracy_numbers(tmp_path):
    """One accuracy number alone must not be shown, so we return None."""
    path = _write_results(tmp_path, "Accuracy (random 80/20 split): 0.9985\n")
    assert load_evaluation(path) is None


def test_real_results_file_in_repo_loads():
    """The real results_metrics.txt in the repo root must parse completely."""
    results = load_evaluation("results_metrics.txt")
    assert results is not None
    assert len(results["comparison"]) == 3
    assert len(results["split_classes"]) == 5
