"""Train the Topic 20 model — Random Forest on NSL-KDD, compared with 2 other models.

Teacher requirements followed here:
- Dataset used: 40,000 rows (requirement: 30,000 to 40,000 rows).
- Training can be done in Google Colab (see train_model_colab.ipynb,
  same code in notebook form) or on a normal laptop. CPU only.
- Code is kept simple, with a comment on almost every line, so we can
  explain and modify any line if sir asks.

Run once:  python train_model.py
It prints both accuracy numbers, compares 3 models, and saves model.pkl
(Random Forest) and results_metrics.txt in this folder.
"""
import os
import time

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

# How many rows of the dataset we use. Teacher requirement is
# 30,000 to 40,000 rows, so we use 40,000.
ROWS_TO_USE = 40000

# Names of all 43 columns in the NSL-KDD file, in order.
# 41 are features, then "label" is the answer, "difficulty" is ignored.
COLUMNS = ["duration", "protocol_type", "service", "flag", "src_bytes",
           "dst_bytes", "land", "wrong_fragment", "urgent", "hot",
           "num_failed_logins", "logged_in", "num_compromised",
           "root_shell", "su_attempted", "num_root", "num_file_creations",
           "num_shells", "num_access_files", "num_outbound_cmds",
           "is_host_login", "is_guest_login", "count", "srv_count",
           "serror_rate", "srv_serror_rate", "rerror_rate",
           "srv_rerror_rate", "same_srv_rate", "diff_srv_rate",
           "srv_diff_host_rate", "dst_host_count", "dst_host_srv_count",
           "dst_host_same_srv_rate", "dst_host_diff_srv_rate",
           "dst_host_same_src_port_rate", "dst_host_srv_diff_host_rate",
           "dst_host_serror_rate", "dst_host_srv_serror_rate",
           "dst_host_rerror_rate", "dst_host_srv_rerror_rate",
           "label", "difficulty"]

# The dataset uses 23 attack names. We group them into 5 classes:
# Normal, DoS, Probe, R2L and U2R. Each set lists one class's names.
DOS = {"back", "land", "neptune", "pod", "smurf", "teardrop"}
PROBE = {"ipsweep", "nmap", "portsweep", "satan"}
R2L = {"ftp_write", "guess_passwd", "imap", "multihop", "phf", "spy",
       "warezclient", "warezmaster"}
U2R = {"buffer_overflow", "loadmodule", "perl", "rootkit"}


def to_class(label):
    """Take one dataset label and return its class name."""
    label = label.strip()          # remove extra spaces, just in case
    if label == "normal":
        return "Normal"
    if label in DOS:
        return "DoS"
    if label in PROBE:
        return "Probe"
    if label in R2L:
        return "R2L"
    if label in U2R:
        return "U2R"
    return "Other"                 # unknown attacks (mainly in test file)


def make_encoder():
    """Build a fresh encoder that turns the 3 text columns into numbers."""
    categorical = ["protocol_type", "service", "flag"]
    # remainder="passthrough" keeps all other columns as they are.
    return ColumnTransformer(
        [("cat", OneHotEncoder(handle_unknown="ignore"), categorical)],
        remainder="passthrough")


def compare_models(X_train, y_train, X_test, y_test, X_real, y_real):
    """Train 3 models on the SAME split and return lines for the results file.

    Every model gets the same training rows and the same two tests:
    the hidden 20% split and the separate KDDTest+ file.
    """
    # Logistic Regression needs numbers on a similar scale, so only it
    # gets a StandardScaler. The two tree models do not need scaling.
    candidates = [
        ("Random Forest", Pipeline([
            ("encode", make_encoder()),
            ("model", RandomForestClassifier(
                n_estimators=100, random_state=42, n_jobs=-1))])),
        ("Decision Tree", Pipeline([
            ("encode", make_encoder()),
            ("model", DecisionTreeClassifier(random_state=42))])),
        ("Logistic Regression", Pipeline([
            ("encode", make_encoder()),
            ("scale", StandardScaler(with_mean=False)),
            ("model", LogisticRegression(max_iter=1000))])),
    ]

    lines = ["Model comparison (same 40,000-row split, same two tests):",
             "Model,Accuracy 80/20 split,Accuracy KDDTest+"]
    for name, candidate in candidates:
        candidate.fit(X_train, y_train)
        split_accuracy = accuracy_score(y_test, candidate.predict(X_test))
        real_accuracy = accuracy_score(y_real, candidate.predict(X_real))
        print(f"{name}: split {split_accuracy:.4f}, KDDTest+ {real_accuracy:.4f}")
        lines.append(f"{name},{split_accuracy:.4f},{real_accuracy:.4f}")
    return lines


def main():
    start = time.time()            # remember start time for the report

    # Step 1: load the full training file (125,973 rows).
    print("Loading data/KDDTrain+.txt ...")
    df = pd.read_csv("data/KDDTrain+.txt", names=COLUMNS)
    print(f"Full file rows: {len(df):,}")

    # Step 2: add a "class" column using our grouping function.
    df["class"] = df["label"].apply(to_class)
    print(df["class"].value_counts().to_string())

    # Step 3: take exactly 40,000 rows (teacher requirement).
    # stratify keeps every class percentage the same as the full file.
    # random_state=42 means we get the same sample every run.
    sample, unused = train_test_split(
        df, train_size=ROWS_TO_USE, random_state=42, stratify=df["class"])
    print(f"\nRows we will use: {len(sample):,}")
    print(sample["class"].value_counts().to_string())

    # Step 4: X = feature columns (questions), y = class (answers).
    X = sample.drop(columns=["label", "difficulty", "class"])
    y = sample["class"]

    # Step 5: split 80% for training (32,000) and 20% for testing
    # (8,000). The model never sees the testing rows while learning.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y)
    print(f"\nTraining rows: {len(X_train):,}  Testing rows: {len(X_test):,}")

    # Step 6: build the model.
    # make_encoder() turns the 3 text columns into numbers.
    encoder = make_encoder()

    # Random Forest = 100 decision trees voting together.
    # To modify: change n_estimators (number of trees) here.
    forest = RandomForestClassifier(
        n_estimators=100, random_state=42, n_jobs=-1)

    # Pipeline joins encoder + forest into one model object, so the
    # Streamlit app can give it raw rows directly.
    model = Pipeline([("encode", encoder), ("forest", forest)])

    # Step 7: train the model on the 32,000 training rows.
    print("Training Random Forest (100 trees, CPU only) ...")
    model.fit(X_train, y_train)

    # Step 8: first accuracy — on the hidden 8,000 testing rows.
    predicted = model.predict(X_test)
    accuracy = accuracy_score(y_test, predicted)
    report = classification_report(y_test, predicted, zero_division=0)
    elapsed = time.time() - start
    print(f"\nAccuracy (80/20 split): {accuracy:.4f}  ({accuracy:.1%})")
    print(f"Training + testing took {elapsed:.0f} seconds.")
    print("\n" + report)

    # Step 9: save the trained model for the Streamlit app.
    joblib.dump(model, "model.pkl")

    # Prepare the results file with both accuracy numbers.
    lines = [f"Dataset used: {ROWS_TO_USE:,} stratified rows from "
             f"KDDTrain+ (125,973 total)",
             f"Split: {len(X_train):,} training rows, "
             f"{len(X_test):,} testing rows",
             f"Accuracy (random 80/20 split): {accuracy:.4f}",
             f"Training + testing time: {elapsed:.0f} seconds",
             "",
             report]

    # Step 10: honest second check on the separate KDDTest+ file.
    # It contains attack types the model never saw, so accuracy will
    # be lower. That is normal, and we report both numbers.
    if os.path.exists("data/KDDTest+.txt"):
        test_df = pd.read_csv("data/KDDTest+.txt", names=COLUMNS)
        y_real = test_df["label"].apply(to_class)
        X_real = test_df.drop(columns=["label", "difficulty"])
        test_predicted = model.predict(X_real)
        test_accuracy = accuracy_score(y_real, test_predicted)
        test_report = classification_report(y_real, test_predicted, zero_division=0)
        print(f"\nAccuracy on separate KDDTest+ file: {test_accuracy:.4f}")
        print(test_report)
        lines += [f"Accuracy on separate KDDTest+ file: {test_accuracy:.4f}",
                  "(lower because KDDTest+ has new attack types; "
                  "R2L/U2R are weak - very few examples of them)",
                  "",
                  test_report]

        # Step 11: compare Random Forest with Decision Tree and
        # Logistic Regression, then add the table to the results file.
        print("\nComparing 3 models ...")
        lines += ["", *compare_models(X_train, y_train, X_test, y_test,
                                      X_real, y_real)]

    # Step 12: write the results file.
    with open("results_metrics.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    print("Saved: model.pkl and results_metrics.txt")


if __name__ == "__main__":
    main()
