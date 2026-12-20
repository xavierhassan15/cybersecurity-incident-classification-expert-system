# Intelligent Cybersecurity Incident Classification Expert System

AI course project — **Topic 20**, COMSATS University Islamabad, Lahore Campus.

A Streamlit web dashboard that classifies cybersecurity incidents like a small Security Operations Center (SOC) tool by pairing a Random Forest machine-learning model (trained on NSL-KDD) with a plain IF-THEN rule-based expert system.

---

## Team & Work Division

| Member | Roll No. | Programme | Responsibility |

| --- | --- | --- | --- |

| **Xavier Hassan** | SP23-BSE-162 | BS Software Engineering | Streamlit dashboard, Classify Single Log UI, expert-system rules & response flow, CSV batch upload, live simulation, SQLite history & export, tests, integration (Phases 1–7 — **built and tested**) |

| **Gull e Hira** | FA24-BCS-034 | BS Computer Science | Dataset & preprocessing, ML model training (`train_model.py` / `train_model_colab.ipynb`), model comparison & Model Evaluation module (**model evaluation/comparison: planned, not built yet**) |

---

## How It Works

Two engines work together on every log:

1. **Machine Learning (`model.pkl` via `classifier.py`)** — A scikit-learn Random Forest pipeline (OneHotEncoder + 100 trees) trained on a **40,000-row stratified sample** from NSL-KDD `KDDTrain+`. It predicts one of the model's classes (`Normal`, `DoS`, `Probe`, `R2L`, `U2R`) with a confidence percentage. Model training is designed to run in **Google Colab** (`train_model_colab.ipynb`, same simple code as `train_model.py`) so no powerful laptop is needed; the downloaded `model.pkl` is placed in the repo root for the local Streamlit app.
2. **Rule-Based Expert System (`expert_system.py`)** — 6 plain IF-THEN rules that assign incident type, severity (`Low`, `Medium`, `High`, `Critical`), a plain-English explanation (**Why**), and a **Recommended action**.

### Key Design Rules
- **Disagreement is always visible:** If the ML model and expert-system rules disagree in *either* direction (including rules = `Normal` while model predicts an attack), the app displays both results and a clear disagreement notice.
- **Rules decide the action:** When model and rules disagree, the explainable expert-system rule decides the recommended response.
- **Recommend only — never execute:** The app only *recommends* actions (such as blocking an IP or isolating a host). It never modifies a firewall, network, or operating system.
- **Rules-only fallback:** If `model.pkl` is missing or unreadable, the app keeps running in rules-only mode with a clear notice.

---

## Features (Built & Tested)

- **Dashboard** — Real-time overview computed via SQL aggregation from `history.db` (zero fake numbers): total incidents classified, model/rule disagreement count, colour + text severity badges (`Critical`, `High`, `Medium`, `Low`), a bar chart by incident type, and the 5 most recent incidents. Shows an explained empty state when history is empty.
- **Classify Single Log** — 4 starter demo presets (`Normal office user`, `Brute force attack`, `DoS flood`, `Port scan`) that reset all 10 form fields cleanly, plain-English labels with help tooltips, input validation, rules + ML confidence + disagreement display, and automatic history saving.
- **Upload CSV** — `.csv`-only file uploader with size (5 MB) and row (1,000 rows) caps, column/type/range validation with plain-English errors, single-call vectorised `predict_proba` batch inference, incident and severity summary counts, plain-text results table (capped at 200 rows on screen), and full CSV export (`classification_results.csv`).
- **Live Simulation** — Cycles through the 4 demo logs every 3 seconds using Streamlit's non-blocking `@st.fragment(run_every=3)` with instant **Start / Stop** controls, automatic stop at 50 entries per session, prominent latest-event display, compact recent-events table, and history logging (`source = simulation`).
- **History** — Local SQLite storage (`history.db`, excluded from Git) listing saved incidents newest first (capped at 200 on screen), bounded CSV export (`incident_history.csv`), and a two-step **Clear history** confirmation.

---

## Project Files

| File | Description |
| --- | --- |
| `app.py` | Thin Streamlit entry point: page config, cached model load, DB init, and 5 tabs |
| `expert_system.py` | 6 plain IF-THEN rules and 4 starter `DEMO_LOGS` (runnable standalone) |
| `classifier.py` | Safe `model.pkl` loader, 41-feature builder, single & one-call batch prediction, bidirectional disagreement check |
| `validation.py` | Input validation for form logs and uploaded CSV files (columns, types, ranges, 5 MB / 1,000-row limits) |
| `history.py` | Standard-library `sqlite3` history store (`init_db`, `add_record`, `add_records`, `list_records`, `get_summary_stats`, `clear_history`, `export_csv`) |
| `simulation.py` | Pure-Python live simulation cycling logic and 50-entry session cap |
| `ui_dashboard.py` | Dashboard home tab (real SQLite metrics, bar chart, 5 newest) and shared colour+text severity badge |
| `ui_classify.py` | Classify Single Log tab (demo selector, 10-field form, session-state result display) |
| `ui_csv.py` | Upload CSV tab (cached per-upload batch results, summary tables, CSV download) |
| `ui_simulation.py` | Live Simulation tab (non-blocking 3s fragment, Start/Stop, cap auto-stop) |
| `ui_history.py` | History tab (newest-first display, CSV download, two-step clear confirmation) |
| `train_model.py` | Local Random Forest training script (Gull's side — 40,000-row stratified sample) |
| `train_model_colab.ipynb` | Google Colab notebook version of model training (Gull's side) |
| `model.pkl` | Trained Random Forest pipeline (8.27 MB, 40,000-row stratified sample) |
| `results_metrics.txt` | Measured classification metrics from the 40,000-row run |
| `sample_logs.csv` | 4 starter CSV log rows matching the required 11-column upload format |
| `requirements.txt` | Python dependencies (`pandas`, `scikit-learn`, `streamlit`, `joblib`, `pytest`) |
| `tests/` | `pytest` unit test suite (`test_expert_system.py`, `test_validation.py`, `test_classifier.py`, `test_history.py`, `test_simulation.py`, `test_dashboard.py`) |
| `MANUAL_TESTS.md` | Step-by-step manual QA script with expected results |
| `PROJECT_CONTEXT.md` | Single source of truth for scope, interfaces, NFRs, and team division |
| `data/KDDTrain+.txt` | NSL-KDD training dataset (125,973 rows total; 40,000 stratified sample used) |
| `data/KDDTest+.txt` | NSL-KDD separate test dataset (22,544 rows, includes unseen attack types) |

---

## How to Run

Requires **Python 3.13** (Windows, CPU only — no GPU or API keys needed).

```powershell
# 1. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. (Optional) Test the expert-system rules standalone
python expert_system.py

# 4. Launch the Streamlit dashboard
streamlit run app.py
```

### How to Run Tests

```powershell
python -m pytest tests/ -v
```

All **43 unit tests** run on CPU in a few seconds and cover rules, validation, classifier feature building/batching/disagreement/corrupt-model fallback, SQLite history & SQL summaries, live simulation cycling/cap, and dashboard aggregation. For browser-level checks, follow `MANUAL_TESTS.md`.

---

## Honest Model Results

Measured from `train_model.py` on **20 Dec 2026** (saved in `results_metrics.txt`) using the teacher-required **40,000-row stratified sample** from `KDDTrain+` (32,000 training / 8,000 testing; CPU only):

- **99.85% accuracy** on the random 80/20 split of those 40,000 rows (8,000 test rows).
- **72.67% accuracy** on the separate `KDDTest+` file (22,544 rows), which includes attack types unseen during training.

Both numbers are reported together. The gap between the in-distribution split and `KDDTest+` is expected on NSL-KDD. The weakest classes are **R2L** and **U2R** because very few examples exist in the 40,000-row sample (only 316 R2L and 17 U2R rows). These are offline benchmark results on NSL-KDD, not live production network claims. Final reported metrics will match Gull's Google Colab run (`results_metrics.txt`).

---

## Scale & Architecture Note

SQLite (`history.db`) and a modular single-process Streamlit app are the right scale for this course project. A real production SOC handling high-volume live traffic would replace local SQLite and in-app polling with a server database, an event queue, and a dedicated SOAR platform.

---

## Project Status

- **Xavier's modules (Phases 1–7):** Complete and tested (5-tab Streamlit dashboard, expert-system integration, CSV upload, live simulation, SQLite history + export, NFR hardening, 43 automated tests, manual QA script).
- **Gull's modules:** Model training (`train_model.py` / `train_model_colab.ipynb`) produces `model.pkl` and `results_metrics.txt`; **model comparison and the Model Evaluation module are planned and not built yet.**
