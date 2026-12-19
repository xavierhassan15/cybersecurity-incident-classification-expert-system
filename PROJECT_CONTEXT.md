# PROJECT_CONTEXT — Intelligent Cybersecurity Incident Classification Expert System

> Put this file in the ROOT of the GitHub repo folder and tell Antigravity:
> "Read PROJECT_CONTEXT.md first and follow it for every task."
> This file is the single source of truth. If a prompt conflicts with it, stop and ask.

## 1. What this project is

- AI course project, **Topic 20**, COMSATS Lahore.
- A **Streamlit web dashboard** (Python) that classifies cybersecurity
  incidents like a small Security Operations Center (SOC) tool.
- Two brains work together:
  1. **Machine learning** — a Random Forest model trained on the NSL-KDD
     dataset. It predicts the incident type with a confidence percentage.
  2. **Expert system** — plain IF-THEN rules in `expert_system.py`. It
     decides severity, explains WHY, and recommends an action.
- If model and rules disagree, the app shows both, the **rule decides the
  action**, and the disagreement is shown to the user. Never hide it.
- The app only *recommends* actions (e.g. "block the IP"). It does not
  execute them. Do not add real firewall/network actions.

### Teacher requirements (given 20 Dec 2026 — these override older notes)

1. **Dataset size: 30,000 to 40,000 rows.** We use exactly **40,000
   rows**: a stratified sample from KDDTrain+ (125,973 rows total),
   keeping every class percentage the same, then an 80/20 split
   (32,000 training / 8,000 testing). The separate KDDTest+ file
   (22,544 rows) is only the honest second check. Never claim the
   model was trained on all 125,973 rows.
2. **Use Google Colab** for model training, because its resources are
   easy to use and no powerful laptop is needed. Gull trains in Colab
   (`train_model_colab.ipynb`, same simple code as `train_model.py`),
   downloads `model.pkl` + `results_metrics.txt`, and puts them in the
   repo root. The Streamlit dashboard itself still runs locally /
   from the repo — Colab is for training, not for hosting the app.
3. **Code must stay simple.** Sir may ask us to modify code on the
   spot, so we must know what every line does. That means: small
   functions, plain names, a comment on almost every non-obvious line,
   no classes/decorators/metaprogramming unless truly needed, no
   clever one-liners, thresholds and settings as named constants at
   the top of the file where practical (e.g. `ROWS_TO_USE = 40000`),
   and every chunk ends with one small modification Xavier can practise
   (change a threshold, a severity, a row count) and then revert.
   If a design choice makes code harder to explain, choose the simpler
   one and say why.

## 2. Team and work division (do not cross these lines)

| Member | Roll No. | Owns |
|---|---|---|
| Xavier Hassan | SP23-BSE-162 | Streamlit app/dashboard, Classify Incident UI, expert-system rules + automation/response flow, CSV upload, live simulation, history, integration/deployment |
| Gull e Hira | FA24-BCS-034 | Dataset/preprocessing, ML model training, model comparison, Model Evaluation module/results |

**Antigravity is helping Xavier with HIS part only.**

- Do NOT rewrite model training, preprocessing, or model evaluation.
- Do NOT edit `train_model.py` or anything in `data/`.
- The trained model arrives as `model.pkl`. Treat it as a black box with
  the interface in section 5. If the interface seems wrong, stop and report
  it — do not "fix" the training side.

## 3. Current state (starter — already working, do not rebuild from zero)

Files that already exist and work:

- `expert_system.py` — 6 IF-THEN rules.
  `classify_by_rules(log)` returns `(incident, severity, action, why)`.
  `DEMO_LOGS` holds 4 demo logs: Normal office user, Brute force attack,
  DoS flood, Port scan. Running `python expert_system.py` prints all 4.
- `app.py` — Streamlit dashboard (single page): demo selectbox, manual
  form (10 fields), classify button, rule result, model prediction with
  confidence, disagreement message. If `model.pkl` is missing it still
  works rules-only and says so. Keep that behaviour.
- `model.pkl` — trained Random Forest (about 12 MB). Already trained.
- `train_model.py` — Gull's side. Do not edit.
- `sample_logs.csv` — 4 example rows, columns in section 5.
- `results_metrics.txt` — measured results (section 8).
- `requirements.txt` — pandas, scikit-learn, streamlit, joblib.

**Not built yet** (this is the work, in small chunks):
CSV upload, live simulation, history, dashboard home page, export,
tests, final polish. Until a feature is built AND tested, never describe
it as done — not in code comments, not in the README.

## 4. Target architecture (small, explainable modules)

Build towards this structure, one chunk at a time. Keep it simple enough
that a student can explain every file in a viva. No frameworks beyond
Streamlit/pandas/scikit-learn/joblib + Python standard library.

```
app.py              Streamlit UI only: pages/tabs, widgets, display.
                    No business logic here beyond calling the modules.
expert_system.py    The 6 rules + DEMO_LOGS. Logic unchanged unless a
                    chunk explicitly says so.
classifier.py       Model loading (cached, loaded once), building the
                    41-feature model row, predict + confidence,
                    model/rules disagreement check.
validation.py       Input validation for the form and CSV rows:
                    required columns, numeric types, allowed ranges,
                    row limits. Returns clear, user-friendly errors.
history.py          SQLite history: init, add record, list newest
                    first, clear, export to CSV. DB file: history.db
                    (add it to .gitignore — it is runtime data).
simulation.py       Live-simulation logic as pure functions (which demo
                    log is next, building a result record). No Streamlit
                    calls inside, so it stays testable.
tests/              pytest tests for rules, validation, classifier
                    feature-row building, history. Fast, CPU-only.
requirements.txt    Only real dependencies. Add pytest only if tests
                    are added, and say so.
README.md           Updated only in the final chunk, describing only
                    what is built and tested.
```

Rules for the architecture:

- One responsibility per file. If a file grows past ~250 lines, say so
  and propose a split instead of silently growing it.
- Pure logic (rules, validation, simulation, feature building) must not
  import Streamlit. Only `app.py` talks to Streamlit.
- No global mutable state except Streamlit `session_state` in `app.py`.
- Every public function gets a short docstring in plain English.
- Plain, readable code over clever code. A student must defend this.

## 5. Fixed interfaces (the contract between the two halves)

### Rule input — a dict with these 10 keys (numbers; missing = 0)

`duration, src_bytes, dst_bytes, num_failed_logins, logged_in (0/1),
root_shell (0/1), count, srv_count, serror_rate (0–1),
diff_srv_rate (0–1)`

### Rule output

`classify_by_rules(log) -> (incident, severity, action, why)`
Severity is one of: Low, Medium, High, Critical.

### CSV format (exactly the `sample_logs.csv` columns)

```
name,duration,src_bytes,dst_bytes,num_failed_logins,logged_in,root_shell,count,srv_count,serror_rate,diff_srv_rate
```

### Model interface

- Load with `joblib.load("model.pkl")`, once, cached
  (`st.cache_resource` in the UI layer or an equivalent single load).
- The model expects a pandas DataFrame with **41 NSL-KDD feature
  columns** (the exact list already in `app.py`: duration,
  protocol_type, service, flag, src_bytes, ... dst_host_rerror_rate).
  The form/CSV provides 10 of them; the rest are filled with 0 and
  protocol_type="tcp", service="http", flag="SF", exactly as the
  current `app.py` does. Preserve this filling logic in `classifier.py`.
- Prediction: `model.predict_proba(df)`, label from `model.classes_`,
  confidence = highest probability.
- For CSV batches, predict the whole DataFrame in ONE `predict_proba`
  call (vectorised), not row by row in a Python loop.
- Output labels come from the model (e.g. normal, dos, probe, r2l, u2r).
  Display them as returned; do not invent new attack types.

If Gull's final model changes any of this, Xavier will update this file.
Until then, this contract is frozen.

## 6. Non-functional requirements (build to these, every chunk)

### Usability
- A first-time user understands the screen in 10 seconds: clear title,
  one obvious primary action per tab, plain-English labels with units
  (e.g. "Failed logins", "Duration (seconds)").
- Demo logs always available so the app can be shown with zero typing.
- Every result shows: incident, severity (text, not colour alone),
  confidence, why, recommended action.
- Empty states are explained ("No history yet — classify a log first"),
  never a blank screen or a raw traceback.
- Errors tell the user what is wrong and how to fix it
  ("CSV is missing column: count"), not a stack trace.

### Performance
- Model loads ONCE (cached), never on every rerun/click.
- Single classification feels instant (target: under ~2 seconds on a
  normal student laptop, CPU only, no GPU anywhere).
- CSV: cap accepted rows (e.g. 1,000) with a clear message above the
  cap; batch-predict; show summary counts, and limit how many result
  rows are rendered at once if the table is large.
- History queries are indexed/limited (newest first, sensible LIMIT),
  not "load everything every rerun".

### Scalability (honest student scale)
- Stateless UI + small modules, so pages/features can be added without
  rewriting. SQLite is the right size for this project; note in the
  README that a real SOC would use a server database + queue/SOAR.
- No hard-coded absolute paths; the app runs from the repo folder on
  Windows with Python 3.13.
- Do not add Redis, Docker, microservices, or cloud services. They are
  out of scope and would hurt, not help, this project.

### Security
- Validate ALL user input: types, ranges (rates 0–1, counts >= 0,
  logged_in/root_shell only 0/1), CSV columns, file type (.csv only)
  and size/row limits before processing.
- Never execute uploaded content. A CSV is data only: no eval, no
  pickle loading from user files, no shell commands built from input.
  The only pickle loaded is the project's own `model.pkl`.
- Display user-supplied text (e.g. CSV `name`) as plain text; do not
  render raw HTML from user input (`unsafe_allow_html` with user data
  is forbidden).
- No secrets in code or repo: no API keys, passwords, or tokens.
  `.streamlit/secrets.toml`, `venv/`, `__pycache__/`, `history.db`
  stay in `.gitignore`.
- The app recommends actions; it must never claim it blocked an IP or
  changed a real system.

### Reliability
- Missing/corrupt `model.pkl` → rules-only mode with a clear notice
  (existing behaviour, keep it).
- Bad CSV (missing column, non-numeric cell, empty file) → one clear
  error, app keeps running.
- Live simulation can always be stopped; it must not freeze the app
  in an unbreakable loop or flood history with unbounded rows
  (cap stored simulation entries per session).

### Maintainability & accessibility
- Small modules (section 4), docstrings, consistent naming, no dead
  code, no commented-out blocks left behind.
- Tests for pure logic (rules, validation, feature row, history) that
  run in seconds with `pytest`.
- Severity is always shown as text; colour is decoration, never the
  only signal. All inputs have labels.

## 7. Working rules for Antigravity (every chunk)

1. **One chunk per session.** Do only the chunk in the prompt. If you
   see another improvement, list it at the end — do not do it.
2. Before editing, state: which files you will touch and why.
   Touch only those files. Never edit `train_model.py`, `data/`, or
   the rule logic in `expert_system.py` unless the chunk says so.
3. Preserve existing behaviour unless the chunk changes it on purpose.
   The 4 demo logs must always classify the same way.
4. No new dependencies without asking first and justifying them.
5. After the chunk: run the app/tests, report exactly what you ran and
   what the result was. If something fails, say so plainly with the
   error — never claim success you did not observe.
6. End every chunk with: (a) 3-line summary of what changed,
   (b) how Xavier can test it himself in under a minute,
   (c) one viva line he can say about this chunk,
   (d) one small modification he can practise himself (sir may ask
   for a live code change), naming the exact file and line/value
   to change and how to revert it.
7. If a requirement here is unclear or seems wrong, stop and ask
   instead of guessing.
8. Git: you may check `git status`/`git diff` and suggest a commit
   message, but you must NOT commit or push on your own. Xavier
   reviews the diff, runs his check, and commits/pushes himself
   (one chunk = one commit). Never force-push, never commit
   `venv/`, `__pycache__/`, `history.db`, `.env`, or any secret,
   and always `git pull` before suggesting a push, because Gull
   pushes to the same repo.

## 8. Honest numbers (never invent, never round away)

With the teacher-required **40,000-row** stratified sample
(32,000 training / 8,000 testing), verified by running the updated
`train_model.py` on 20 Dec 2026:

- **99.85% accuracy** on the random 80/20 split of those 40,000 rows.
- **72.67% accuracy** on the separate KDDTest+ file (22,544 rows),
  which contains attack types unseen in training.

The final reported numbers are the ones from Gull's actual Google
Colab run (`results_metrics.txt` she downloads). If they differ
slightly, use hers and update this section — never keep a number
that does not match the saved results file. The earlier starter
numbers (99.9% / 72.7% on the full 125,973-row file) are superseded
by the 40,000-row requirement; do not mix the two sets.

Both numbers are always reported together. The gap is expected for
NSL-KDD. Weakest classes: R2L and U2R (very few training examples —
only 316 R2L and 17 U2R rows in the 40,000 sample). These are
benchmark results, not live-traffic claims. Do not invent any other
metric, user count, or performance figure anywhere.
