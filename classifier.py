"""ML classification helpers for Topic 20 (pure Python — no Streamlit).

This module treats model.pkl as a black box:
- loads model.pkl safely (returns None if missing or unreadable)
- turns a 10-field log dict or DataFrame into the 41 NSL-KDD features
- predicts (label, confidence) for one log or a batch in one call
- checks whether the ML model and expert-system rules disagree
"""

import joblib
import pandas as pd

from expert_system import classify_by_rules

# Default path to the trained Random Forest model in the repo root.
MODEL_PATH = "model.pkl"

# Default categorical values used when only the 10 dashboard fields are provided.
DEFAULT_PROTOCOL = "tcp"
DEFAULT_SERVICE = "http"
DEFAULT_FLAG = "SF"

# The 10 numeric fields collected from the form or CSV upload.
LOG_FIELDS = [
    "duration",
    "src_bytes",
    "dst_bytes",
    "num_failed_logins",
    "logged_in",
    "root_shell",
    "count",
    "srv_count",
    "serror_rate",
    "diff_srv_rate",
]

# Exact 41 NSL-KDD feature columns expected by model.pkl, in order.
MODEL_FEATURE_COLUMNS = [
    "duration", "protocol_type", "service", "flag", "src_bytes",
    "dst_bytes", "land", "wrong_fragment", "urgent", "hot",
    "num_failed_logins", "logged_in", "num_compromised",
    "root_shell", "su_attempted", "num_root",
    "num_file_creations", "num_shells", "num_access_files",
    "num_outbound_cmds", "is_host_login", "is_guest_login",
    "count", "srv_count", "serror_rate", "srv_serror_rate",
    "rerror_rate", "srv_rerror_rate", "same_srv_rate",
    "diff_srv_rate", "srv_diff_host_rate", "dst_host_count",
    "dst_host_srv_count", "dst_host_same_srv_rate",
    "dst_host_diff_srv_rate", "dst_host_same_src_port_rate",
    "dst_host_srv_diff_host_rate", "dst_host_serror_rate",
    "dst_host_srv_serror_rate", "dst_host_rerror_rate",
    "dst_host_srv_rerror_rate",
]


def load_model(model_path=MODEL_PATH):
    """Load and return the trained model, or None if missing/unreadable/invalid."""
    try:
        model = joblib.load(model_path)
    except Exception:
        # Missing or corrupt model.pkl keeps the app working in rules-only mode.
        return None

    # Confirm the loaded object supports the expected scikit-learn interface.
    if not hasattr(model, "predict_proba") or not hasattr(model, "classes_"):
        return None

    return model


def build_feature_row(log):
    """Build one 41-feature dict from a 10-field log dict."""
    # Start every feature at 0, then fill the 3 default text columns.
    row = {}
    for column in MODEL_FEATURE_COLUMNS:
        row[column] = 0

    row["protocol_type"] = DEFAULT_PROTOCOL
    row["service"] = DEFAULT_SERVICE
    row["flag"] = DEFAULT_FLAG

    # Copy the 10 dashboard fields into the feature row (missing = 0).
    for field in LOG_FIELDS:
        row[field] = log.get(field, 0)

    return row


def build_feature_dataframe(logs_df):
    """Build a 41-column DataFrame from a DataFrame of 10-field logs."""
    row_count = len(logs_df)
    data = {}

    # Fill every column with zeros first so all 41 columns exist in order.
    for column in MODEL_FEATURE_COLUMNS:
        data[column] = [0] * row_count

    features_df = pd.DataFrame(data)
    features_df["protocol_type"] = DEFAULT_PROTOCOL
    features_df["service"] = DEFAULT_SERVICE
    features_df["flag"] = DEFAULT_FLAG

    # Copy each provided log field into the matching model column.
    for field in LOG_FIELDS:
        if field in logs_df.columns:
            features_df[field] = logs_df[field].values

    return features_df


def _top_prediction(classes, probabilities):
    """Return (label, confidence) for the highest probability in one row."""
    best_index = 0
    best_prob = float(probabilities[0])

    for index in range(1, len(probabilities)):
        prob = float(probabilities[index])
        if prob > best_prob:
            best_prob = prob
            best_index = index

    # Keep the exact class label casing returned by model.classes_.
    return str(classes[best_index]), best_prob


def predict_one(model, log):
    """Predict (label, confidence) for one log dict, or (None, None) if no model."""
    if model is None:
        return None, None

    try:
        row = build_feature_row(log)
        features_df = pd.DataFrame([row])
        probabilities = model.predict_proba(features_df)[0]
        return _top_prediction(model.classes_, probabilities)
    except Exception:
        return None, None


def predict_batch(model, logs_df):
    """Predict [(label, confidence), ...] for a DataFrame in ONE predict_proba call."""
    if len(logs_df) == 0:
        return []

    if model is None:
        return [(None, None)] * len(logs_df)

    # Vectorised batch prediction: one model call for all rows.
    try:
        features_df = build_feature_dataframe(logs_df)
        all_probabilities = model.predict_proba(features_df)
    except Exception:
        return [(None, None)] * len(logs_df)

    results = []
    for row_probabilities in all_probabilities:
        results.append(_top_prediction(model.classes_, row_probabilities))

    return results


def models_disagree(rule_incident, model_label):
    """Return True when the rule result and ML model label disagree in either direction."""
    if not rule_incident or not model_label:
        return False

    # Rule incidents start with their class name (e.g. "Normal", "DoS — ...", "R2L — ...").
    rule_class = rule_incident.strip().split()[0].lower()
    model_class = str(model_label).strip().lower()
    return rule_class != model_class


def classify_csv_rows(logs_df, model):
    """Classify every validated CSV row with rules + one batch ML prediction call."""
    # Convert the 10 log fields to numeric types so rules and model get clean numbers.
    clean_df = logs_df.copy()
    for field in LOG_FIELDS:
        clean_df[field] = pd.to_numeric(clean_df[field])

    # Run ONE vectorised predict_proba call for the whole batch.
    predictions = predict_batch(model, clean_df)

    result_rows = []
    for index, (_, row) in enumerate(clean_df.iterrows()):
        raw_name = row.get("name", "")
        if pd.isna(raw_name) or str(raw_name).strip() == "":
            log_name = f"Row {index + 1}"
        else:
            log_name = str(raw_name)

        # Build the 10-field dict expected by classify_by_rules.
        log = {}
        for field in LOG_FIELDS:
            log[field] = row[field]

        incident, severity, action, why = classify_by_rules(log)
        model_label, confidence = predictions[index]

        if model_label is None:
            model_text = "Rules only"
            confidence_text = "N/A"
            disagreement_text = "N/A"
        else:
            model_text = model_label
            confidence_text = f"{confidence:.0%}"
            if models_disagree(incident, model_label):
                disagreement_text = "Yes — rule decides"
            else:
                disagreement_text = "No"

        result_rows.append({
            "name": log_name,
            "incident": incident,
            "severity": severity,
            "model_label": model_text,
            "confidence": confidence_text,
            "disagreement": disagreement_text,
            "why": why,
            "recommended_action": action,
        })

    return pd.DataFrame(result_rows)
