"""Model evaluation logic for Topic 20 (pure Python - no Streamlit).

This module only READS results_metrics.txt (written by train_model.py)
and turns it into simple lists and dicts that ui_evaluation.py can show.
It never trains a model and never invents a number.
"""

# File written by train_model.py in the repo root.
RESULTS_PATH = "results_metrics.txt"

# The model saved as model.pkl and used by the dashboard.
CHOSEN_MODEL = "Random Forest"

# Start of the lines that hold the two accuracy numbers.
SPLIT_ACCURACY_PREFIX = "Accuracy (random 80/20 split):"
KDDTEST_ACCURACY_PREFIX = "Accuracy on separate KDDTest+ file:"

# Start of the comparison block (header line + one line per model).
COMPARISON_TITLE = "Model comparison"

# Plain-English reason why KDDTest+ accuracy is lower.
KDDTEST_EXPLANATION = (
    "KDDTest+ is a separate file that contains attack types the model "
    "never saw during training. The model cannot name an attack it has "
    "never learned, so accuracy drops. This is expected for NSL-KDD and is "
    "the more honest of the two numbers."
)

# Reminder that these are benchmark results only.
BENCHMARK_NOTE = (
    "These are NSL-KDD benchmark results, not a claim about live "
    "organisational traffic."
)


def read_results_text(path=RESULTS_PATH):
    """Return the text of the results file, or None if it cannot be read."""
    try:
        with open(path, "r") as results_file:
            return results_file.read()
    except OSError:
        return None


def find_accuracy(text, prefix):
    """Return the number after `prefix` (for example 0.9985), or None."""
    for line in text.splitlines():
        if line.startswith(prefix):
            try:
                return float(line[len(prefix):].strip())
            except ValueError:
                return None
    return None


def format_percent(value):
    """Turn 0.9985 into '99.85%'."""
    return f"{value * 100:.2f}%"


def parse_comparison(text):
    """Return one dict per model from the 'Model comparison' block."""
    models = []
    in_block = False
    for line in text.splitlines():
        if line.startswith(COMPARISON_TITLE):
            in_block = True
            continue
        if not in_block:
            continue
        parts = line.split(",")
        # Skip the header line ("Model,Accuracy ...") and blank lines.
        if len(parts) != 3 or parts[0] == "Model":
            continue
        try:
            models.append({
                "model": parts[0],
                "split_accuracy": float(parts[1]),
                "kddtest_accuracy": float(parts[2]),
            })
        except ValueError:
            continue
    return models


def parse_class_row(line):
    """Turn one report line into a dict, or None if it is not a class row.

    A class row looks like:  DoS   0.92   1.00   0.96   5741
    """
    parts = line.split()
    if len(parts) != 5:
        return None
    try:
        return {
            "class": parts[0],
            "precision": float(parts[1]),
            "recall": float(parts[2]),
            "f1": float(parts[3]),
            "support": int(parts[4]),
        }
    except ValueError:
        return None


def parse_class_reports(text):
    """Return (split_rows, kddtest_rows): per-class scores for both tests."""
    split_rows = []
    kddtest_rows = []
    current = split_rows            # the first report is the 80/20 split
    for line in text.splitlines():
        if line.startswith(KDDTEST_ACCURACY_PREFIX):
            current = kddtest_rows  # reports after this line are KDDTest+
        elif line.startswith(COMPARISON_TITLE):
            break                   # the comparison block has no class rows
        row = parse_class_row(line)
        if row is not None:
            current.append(row)
    return split_rows, kddtest_rows


def count_unseen_rows(kddtest_rows):
    """Return how many KDDTest+ rows are labelled 'Other' (unseen attacks)."""
    for row in kddtest_rows:
        if row["class"] == "Other":
            return row["support"]
    return 0


def load_evaluation(path=RESULTS_PATH):
    """Read the results file and return one dict, or None if unavailable."""
    text = read_results_text(path)
    if text is None:
        return None

    split_accuracy = find_accuracy(text, SPLIT_ACCURACY_PREFIX)
    kddtest_accuracy = find_accuracy(text, KDDTEST_ACCURACY_PREFIX)
    # Both numbers are always shown together, so we need both.
    if split_accuracy is None or kddtest_accuracy is None:
        return None

    split_rows, kddtest_rows = parse_class_reports(text)
    return {
        "chosen_model": CHOSEN_MODEL,
        "split_accuracy": split_accuracy,
        "kddtest_accuracy": kddtest_accuracy,
        "comparison": parse_comparison(text),
        "split_classes": split_rows,
        "kddtest_classes": kddtest_rows,
        "unseen_rows": count_unseen_rows(kddtest_rows),
    }


def comparison_table_data(results):
    """Return table rows (list of dicts) for the model comparison table."""
    rows = []
    for item in results["comparison"]:
        name = item["model"]
        if name == results["chosen_model"]:
            name = name + " (chosen)"
        rows.append({
            "Model": name,
            "Accuracy (80/20 split)": format_percent(item["split_accuracy"]),
            "Accuracy (KDDTest+)": format_percent(item["kddtest_accuracy"]),
        })
    return rows


def class_table_data(class_rows):
    """Return table rows (list of dicts) for a per-class precision/recall/F1 table."""
    rows = []
    for row in class_rows:
        rows.append({
            "Class": row["class"],
            "Precision": f"{row['precision']:.2f}",
            "Recall": f"{row['recall']:.2f}",
            "F1-score": f"{row['f1']:.2f}",
            "Rows tested": row["support"],
        })
    return rows
