# Student Dropout Risk Analysis (AI/ML + Data Science)

An early-warning system for colleges. It estimates each student's risk of dropping out (**Low / Medium / High**), explains **why**, suggests **what to do**, and can email a warning to the student's parents.

> **Status:** academic prototype (Review 1). The risk score in the web app is currently rule-weighted; the machine-learning pipeline in `ml/` is the path to replace it with a trained model. The bundled data is **synthetic**.

## Features
- **Login** with email-format and strong-password checks (demo login, front-end only)
- **Single-student prediction** with reasons, recommended actions and video-help links
- **Bulk upload** of CSV, Excel and Word (table) files, one or many at once
- **Automatic data cleaning:** column matching, duplicates, missing values, out-of-range values, standardised fee/income/backlog fields
- **Separate Low, Medium and High risk pages** with reasons and actions for each student
- **Parent alerts:** warning emails to parents of Medium/High risk students, with a Sent / Seen / Replied status column
- **ML pipeline** comparing Logistic Regression, Random Forest and Gradient Boosting

## How it fits together
```mermaid
flowchart LR
  A[Dataset CSV / Excel / Word] --> B[Web app: clean + score]
  B --> C[Low / Medium / High pages<br>reasons + actions]
  B --> D[Parent alerts page]
  D -->|HTTPS + access key| E[Flask server]
  E -->|SMTP| F[Parents' Gmail]
  F -->|IMAP: replies| E
  G[ml/train_model.py] -.->|future: trained model| B
```

## Repository structure
| Path | What it is |
|---|---|
| `frontend/index.html` | The whole web app in one file (no build step) |
| `backend/` | Flask server that sends parent emails and tracks Sent / Seen / Replied |
| `ml/` | Model training and comparison script (scikit-learn) |
| `data/` | Synthetic sample datasets (clean, Excel batch, deliberately messy) |
| `docs/` | Review 1 presentation |

## Quick start

### 1. Web app only (no setup)
Open `frontend/index.html` in a browser. Log in (use an email format and a password of 8+ characters with letters, numbers and a special character), go to **Upload data**, click **Use sample data** or upload files from `data/`.

### 2. Automatic parent emails (optional)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # edit: Gmail address, Gmail App Password, API_KEY
python app.py               # runs on http://localhost:5000
```
Gmail needs 2-Step Verification and an **App password** (Google Account > Security). Enable IMAP in Gmail settings so replies can be detected. In the web app open **Parent alerts**, enter `http://localhost:5000` and your `API_KEY`, then use **Send warning to all Medium and High risk parents**, or tick the automatic option. **Test with your own email addresses first.**

### 3. Train the models
```bash
pip install -r ml/requirements.txt
python ml/train_model.py
```
Prints cross-validated F1, ROC-AUC, precision/recall and confusion matrices for the three models and saves the best one to `ml/model.joblib`.

## Dataset format
| Column | Meaning |
|---|---|
| `Name` | Student name |
| `Attendance` | Percent (0-100) |
| `CGPA` | 0-10 scale (marks out of 100 are converted automatically) |
| `Backlogs` | Number of pending backlogs |
| `Fees` | Paid / Pending / Overdue |
| `Income` | Low / Mid / High |
| `Engagement` | 1-5 |
| `ParentEmail` | Parent or guardian email (needed for alerts) |
| `Dropout` | Yes / No label, used only for ML training |

Other columns (`Roll_No`, `Department`, `Semester`) are ignored by the web app.

## Risk bands (current rule-weighted score, 0-100)
Low: below 25. Medium: 25 to 49. High: 50 and above. Points come from low attendance, low CGPA, backlogs, unpaid fees, low family income and low engagement.

## Deploying
- **Web app:** drag the `frontend` folder onto [Netlify Drop](https://app.netlify.com/drop), or use GitHub Pages.
- **Server:** deploy `backend/` on Render or Railway with start command `gunicorn app:app`, set the same variables as `.env`, set `PUBLIC_URL` to the server's address and `ALLOWED_ORIGINS` to the web app's address.

## Limitations and responsible use
- The sample data is synthetic; do not report its results as real findings.
- "Seen by parent" uses a tracking image and is unreliable; "Replied" is the dependable status.
- The login is a front-end demo, not real authentication.
- Emailing parents about student performance needs college approval, parental consent and compliance with data-protection rules (for example India's DPDP Act 2023). Never commit real student data or secrets to a public repository.
- A risk score is a prompt for a supportive conversation, not a verdict on a student.

## Roadmap
- Replace the rule-weighted score with the trained model (API endpoint)
- SHAP explanations for per-student reasons
- Real authentication and a database
- Evaluation on a real dataset such as the UCI "Predict Students' Dropout and Academic Success" dataset

## Team
| Name | USN |
|---|---|
| [Member 1] | [USN] |
| [Member 2] | [USN] |

## License
MIT. See `LICENSE`.
