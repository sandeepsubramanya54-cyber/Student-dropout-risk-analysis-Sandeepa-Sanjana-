"""Train and compare dropout-prediction models.

Usage (from the repository root):
    pip install -r ml/requirements.txt
    python ml/train_model.py

The bundled data is SYNTHETIC. For real results, replace the files in data/ with real
student records (same columns) or adapt FEATURES for another dataset such as the UCI
"Predict Students' Dropout and Academic Success" dataset.
"""
from pathlib import Path
import joblib, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
NUM = ["Attendance", "CGPA", "Backlogs", "Engagement"]
CAT = ["Fees", "Income"]
TARGET = "Dropout"

df = pd.concat([pd.read_csv(ROOT / "data/students_dataset_200.csv"),
                pd.read_excel(ROOT / "data/students_dataset_batch2.xlsx")], ignore_index=True)
df = df.drop_duplicates(subset=["Roll_No"]).dropna(subset=NUM + CAT + [TARGET])
X, y = df[NUM + CAT], (df[TARGET] == "Yes").astype(int)
print(f"{len(df)} students, dropout rate {y.mean():.1%}")

prep = ColumnTransformer([("num", StandardScaler(), NUM),
                          ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])
models = {
    "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
    "Random Forest": RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42),
    "Gradient Boosting": GradientBoostingClassifier(random_state=42),
}
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
cv = StratifiedKFold(5, shuffle=True, random_state=42)
best, best_f1 = None, -1
for name, clf in models.items():
    pipe = Pipeline([("prep", prep), ("clf", clf)])
    f1_cv = cross_val_score(pipe, Xtr, ytr, cv=cv, scoring="f1").mean()
    pipe.fit(Xtr, ytr)
    pred, proba = pipe.predict(Xte), pipe.predict_proba(Xte)[:, 1]
    print(f"\n=== {name} ===\n5-fold CV F1 (train): {f1_cv:.3f} | test ROC-AUC: {roc_auc_score(yte, proba):.3f}")
    print(classification_report(yte, pred, target_names=["Stays", "Dropout"], digits=3))
    print("Confusion matrix [[TN FP] [FN TP]]:\n", confusion_matrix(yte, pred))
    if f1_cv > best_f1:
        best, best_f1, best_name = pipe, f1_cv, name
joblib.dump(best, ROOT / "ml/model.joblib")
print(f"\nSaved best model by CV F1: {best_name} -> ml/model.joblib")
