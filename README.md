# Intelligent Cybersecurity Incident Classification Expert System

AI course project — **Topic 20**. A Streamlit web dashboard that classifies
cybersecurity incidents using a Random Forest model trained on NSL-KDD,
combined with a rule-based expert system that explains the decision and
recommends an action — like a small Security Operations Center (SOC)
automation tool.

## Team

| Member | Roll No. | Programme |
| --- | --- | --- |
| Xavier Hassan | SP23-BSE-162 | BS Software Engineering |
| Gull e Hira | FA24-BCS-034 | BS Computer Science |

COMSATS University Islamabad, Lahore Campus.

## What it does

Paste a network log (or try a demo log) and the dashboard shows:

- **Incident type** — Normal, DoS, Probe (port scan), R2L (remote login attack), or U2R (privilege escalation)
- **ML confidence** — what the Random Forest model predicts, with a percentage
- **Severity** — Low / Medium / High / Critical
- **Explanation** — which expert-system rule matched, and why
- **Recommended action** — for example, block the source IP, or isolate the machine

If the model and the rules disagree, the app shows both and the rule
decides the action. That is the explainable part of the system.

## How it works

1. **Machine learning** (`train_model.py`) — a Random Forest model
   (100 trees) trained on the real NSL-KDD dataset (`data/KDDTrain+.txt`,
   125,973 rows). It saves the trained model as `model.pkl`.
2. **Expert system** (`expert_system.py`) — 6 plain IF-THEN rules, no
   machine learning. For example: 10 or more failed logins in a short
   time = brute-force attack, High severity, block the IP and force a
   password reset.
3. **Dashboard** (`app.py`) — a Streamlit web app. A form takes the log
   details, runs the rules, loads `model.pkl` if it exists, and shows the
   incident, severity, explanation and action.

## Files

| File | What it is |
| --- | --- |
| `app.py` | Streamlit dashboard |
| `expert_system.py` | The 6 IF-THEN rules + 4 demo logs |
| `train_model.py` | Trains the Random Forest model, saves `model.pkl` |
| `model.pkl` | Trained model (already trained, 12 MB) |
| `requirements.txt` | Python packages: pandas, scikit-learn, streamlit, joblib |
| `sample_logs.csv` | 4 example logs to try in the app |
| `results_metrics.txt` | Full accuracy and per-class results |
| `data/KDDTrain+.txt` | NSL-KDD training data (125,973 rows, 19 MB) |
| `data/KDDTest+.txt` | NSL-KDD separate test data (22,544 rows, 3.3 MB) |

## How to run it

No GPU needed. No API key needed. Internet is needed only once, for
`pip install`.

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac / Linux:
# source venv/bin/activate
pip install -r requirements.txt
python expert_system.py   # test the rules — works before any training
python train_model.py     # trains the model (CPU only)
streamlit run app.py      # opens the dashboard in your browser
```

## Results (measured 25 Nov 2026, CPU only)

- **Training time: 9 seconds** on a plain CPU.
- **Accuracy 99.9%** on a random 80/20 split of the training file.
- **Accuracy 72.7%** on the separate `KDDTest+.txt` file, which contains
  new attack types the model never saw in training.

Both numbers are reported, not just the first — the gap is normal for
NSL-KDD. The weakest classes are R2L and U2R, because there are very few
examples of them in the training data (R2L: 995 rows, U2R: only 52).
Full numbers are in `results_metrics.txt`.

## Work division

- **Xavier Hassan** — Streamlit web app and dashboard, expert-system
  rules and automation/response flow, integration, deployment, history
  and live simulation.
- **Gull e Hira** — Dataset and preprocessing, ML model training, and
  the Model Evaluation module and results.

## Status

Work in progress. The rules, model training and dashboard form are
working. CSV upload, live simulation, history and the full 5-module
dashboard are planned next, and are not claimed as done here.
