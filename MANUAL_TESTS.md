# Manual QA Test Script — Topic 20

Run through these numbered steps from a clean terminal in the repo root to verify every user-facing feature end to end.

## Setup

1. Activate the virtual environment and start the app:
   ```powershell
   .\venv\Scripts\Activate.ps1
   streamlit run app.py
   ```
   - **Expected:** The browser opens **Intelligent Cybersecurity Incident Classification** with the one-line subtitle and 6 tabs in order: **Dashboard**, **Classify Single Log**, **Upload CSV**, **Live Simulation**, **History**, **Model Evaluation**. No error banner or traceback appears.

---

## 1. Empty States (Start Clean)

2. Open the **History** tab. If old test rows exist, click **Clear history** -> **Yes, delete all history**.
   - **Expected:** **History** shows `"No history yet — classify a log or upload a CSV first."`
3. Open the **Dashboard** tab.
   - **Expected:** **Dashboard** shows the explained empty state (`"No incidents classified yet..."`) with no fake numbers or placeholder charts.

---

## 2. The 4 Demo Logs (Classify Single Log Tab)

4. Open **Classify Single Log**, select **Normal office user**, and click **Classify this log**.
   - **Expected:**
     - Incident: `Normal`
     - Severity badge: green `Severity: Low`
     - Model says: `Normal (confidence 88%)`
     - No disagreement warning shown.
     - Recommended action: `"No action — just keep the log for records."`
5. Select **Brute force attack** and click **Classify this log**.
   - **Expected:**
     - Form fields update automatically (`Failed logins = 12`, `Connections = 5`).
     - Incident: `R2L — Brute Force login attack`
     - Severity badge: orange `Severity: High`
     - Model says: `Normal (confidence 62%)`
     - Yellow disagreement warning appears, stating the rule decides the action.
6. Select **DoS flood** and click **Classify this log**.
   - **Expected:**
     - Form fields update automatically (`Connections = 250`, `Failed-connection rate = 0.90`).
     - Incident: `DoS — Denial of Service flood`
     - Severity badge: red `Severity: Critical`
     - Model says: `Normal (confidence 51%)`
     - Yellow disagreement warning appears.
7. Select **Port scan** and click **Classify this log**.
   - **Expected:**
     - Form fields update automatically (`Same-service connections = 30`, `Different-service rate = 0.80`).
     - Incident: `Probe — Port / service scanning`
     - Severity badge: blue `Severity: Medium`
     - Model says: `Normal (confidence 47%)`
     - Yellow disagreement warning appears.

---

## 3. Manual Log & Form Reset Check

8. On **Classify Single Log**, manually set `Root shell gained?` to `1` (leave other fields as-is) and click **Classify this log**.
   - **Expected:**
     - Incident: `U2R — Privilege Escalation` (root shell rule has highest priority)
     - Severity badge: red `Severity: Critical`
     - Recommended action: `"Isolate the machine and check what the attacker changed."`
     - The result stays visible on screen immediately after submission.
9. Select **Normal office user** again from **Try a demo log**.
   - **Expected:** Every form field resets cleanly to Normal office user values (`Root shell gained? = 0`, `Bytes sent = 491`, `Logged in? = 1`, `Different-service rate = 0.00`).

---

## 4. Dashboard Sync Check (Without Browser Refresh)

10. Immediately click the **Dashboard** tab (do NOT refresh the browser).
    - **Expected:**
      - `Total Incidents Classified = 5` (matches the 5 classifications from Steps 4–8).
      - Severity counts match: `Critical: 2`, `High: 1`, `Medium: 1`, `Low: 1`.
      - **Incidents by Type** bar chart renders with all 5 incident types.
      - **5 Most Recent Incidents** lists the 5 entries newest first (starting with the `U2R — Privilege Escalation` manual log).

---

## 5. CSV Upload (Valid File & Bad File)

11. Open **Upload CSV** and upload `sample_logs.csv`.
    - **Expected:**
      - `Logs classified = 4`, `Model / rule disagreements = 3`.
      - **By Incident** and **By Severity** summaries show 1 Normal/Low, 1 R2L/High, 1 DoS/Critical, 1 Probe/Medium.
      - Plain-text results table shows all 4 rows with `why` and `recommended_action`.
      - Clicking **Download results as CSV** downloads `classification_results.csv` without re-inserting duplicate rows into History.
      - Switching straight to **Dashboard** shows `Total Incidents Classified = 9` immediately (5 + 4).
12. Create a temporary bad CSV (e.g. copy `sample_logs.csv` and delete the `count` column, or replace a numeric cell with `"abc"`) and upload it.
    - **Expected:**
      - Clear red error message appears (e.g. `"CSV is missing column: count"` or `"Row 2: Field 'count' must be a number."`).
      - No Python traceback appears; the app stays responsive and usable.
      - Delete the temporary bad CSV after testing.

---

## 6. Live Simulation (Start & Stop)

13. Open **Live Simulation** and click **Start simulation**.
    - **Expected:**
      - A new simulated event appears every 3 seconds, cycling **Normal office user -> Brute force attack -> DoS flood -> Port scan**.
      - The latest event is shown prominently with severity badge, timestamp, model prediction + confidence, disagreement warning where applicable, explanation, and recommended action.
      - A compact table below lists recent simulated events.
14. After 4–5 events, click **Stop**.
    - **Expected:**
      - Simulation stops immediately (no frozen page).
      - Status shows `Stopped — N / 50 entries generated this session.` and the latest event remains visible.
      - Opening **History** shows those events saved with `source = simulation`.

---

## 7. History, Export, and Confirmed Clear

15. Open **History**.
    - **Expected:**
      - All saved records appear newest first with columns `timestamp, source, name, incident, severity, model_label, confidence, disagreement, recommended_action`.
      - Total count matches **Dashboard** `Total Incidents Classified`.
16. Click **Download history as CSV**.
    - **Expected:** Downloads `incident_history.csv` containing the header and saved rows newest first.
17. Click **Clear history**, then click **Cancel**.
    - **Expected:** Confirmation warning appears and disappears on Cancel; all saved records remain intact.
18. Click **Clear history**, then click **Yes, delete all history**.
    - **Expected:** All records are deleted; **History** and **Dashboard** both return to their explained empty states.

---

## 8. Missing-Model Rules-Only Mode

19. Stop Streamlit (`Ctrl+C`), temporarily rename `model.pkl` to `model.pkl.bak`, and start `streamlit run app.py` again.
    - **Expected:**
      - A clear blue notice appears at the top: `"Model not loaded (model.pkl is missing or unreadable) — showing rules only..."`
      - Classifying **DoS flood** on **Classify Single Log** still works (`DoS — Denial of Service flood`, `Severity: Critical`) with no crash.
      - Uploading `sample_logs.csv` on **Upload CSV** still classifies all 4 rows with `model_label = Rules only` and `confidence = N/A`.
20. Stop Streamlit and rename `model.pkl.bak` back to `model.pkl`.
    - **Expected:** Restarting `streamlit run app.py` loads the model normally with no rules-only banner.

---

## 9. Model Evaluation Tab

21. Open the **Model Evaluation** tab.
    - **Expected:** Shows chosen model **Random Forest** with both accuracy numbers (**99.85%** on the random 80/20 split and **72.67%** on the separate `KDDTest+` file), the explanation of why `KDDTest+` is lower, the 3-model comparison table (**Random Forest**, **Decision Tree**, **Logistic Regression**), and the per-class score tables.
