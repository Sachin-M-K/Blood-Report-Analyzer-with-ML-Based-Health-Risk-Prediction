"""Trains one Random Forest per condition and saves them to model.joblib.

The training rows are generated from clinical thresholds so the project runs
without any download. To use real data (UCI CKD, Indian Liver Patient, etc.),
replace the sample() / rule() part with a pandas DataFrame and keep the rest.
"""
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier

rng = np.random.default_rng(42)

# For each feature: (healthy mean, healthy spread, lowest value, highest value).
# "sex" is None because it is just 1 (male) or 0 (female).
CONDITIONS = {
    "Diabetes": {
        "features": {"glucose": (90, 10, 60, 300), "hba1c": (5.2, 0.4, 4, 13)},
        "rule": lambda d: (d["glucose"] >= 110) | (d["hba1c"] >= 6.0),
    },
    "Heart disease": {
        "features": {
            "total_cholesterol": (180, 20, 120, 320),
            "ldl": (90, 15, 50, 230),
            "hdl": (55, 8, 20, 90),
            "triglycerides": (120, 25, 50, 450),
        },
        "rule": lambda d: (d["total_cholesterol"] >= 240) | (d["ldl"] >= 160)
        | (d["triglycerides"] >= 200) | (d["hdl"] < 35),
    },
    "Kidney disease": {
        "features": {"creatinine": (0.9, 0.15, 0.4, 6), "urea": (28, 6, 10, 150)},
        "rule": lambda d: (d["creatinine"] > 1.4) | (d["urea"] > 50),
    },
    "Liver disease": {
        "features": {
            "alt": (28, 8, 8, 300),
            "ast": (26, 7, 8, 300),
            "bilirubin": (0.7, 0.2, 0.1, 8),
        },
        "rule": lambda d: (d["alt"] > 80) | (d["ast"] > 80) | (d["bilirubin"] > 2),
    },
    "Thyroid disorders": {
        "features": {"tsh": (2.0, 0.8, 0.01, 30), "t4": (8, 1.5, 2, 20)},
        "rule": lambda d: (d["tsh"] > 4.5) | (d["tsh"] < 0.3) | (d["t4"] < 4.5) | (d["t4"] > 12.5),
    },
    "Infection": {
        "features": {"wbc": (7500, 1500, 1500, 25000), "crp": (2, 1.5, 0, 150), "esr": (8, 4, 0, 100)},
        "rule": lambda d: (d["wbc"] > 11000) | (d["crp"] > 10) | (d["esr"] > 30),
    },
    "Anemia": {
        "features": {"hemoglobin": (14, 1.2, 5, 19), "sex": None},
        "rule": lambda d: d["hemoglobin"] < np.where(d["sex"] == 1, 13, 12),
    },
}


def sample(spec, n):
    mean, spread, low, high = spec
    healthy = rng.normal(mean, spread, n)
    anything = rng.uniform(low, high, n)
    return np.clip(np.where(rng.random(n) < 0.5, healthy, anything), low, high)


def train(path="model.joblib"):
    models = {}
    n = 3000
    for name, cond in CONDITIONS.items():
        data = {
            f: (rng.integers(0, 2, n) if spec is None else sample(spec, n))
            for f, spec in cond["features"].items()
        }
        # Blur the values a little before applying the rule, so risk rises
        # smoothly near a cut-off instead of jumping from 0% to 100%.
        blurred = {
            f: v if cond["features"][f] is None
            else v + rng.normal(0, 0.03 * (cond["features"][f][3] - cond["features"][f][2]), n)
            for f, v in data.items()
        }
        y = cond["rule"](blurred).astype(int)
        flip = rng.random(n) < 0.04          # a little noise, like real labels
        y = np.where(flip, 1 - y, y)
        X = np.column_stack([data[f] for f in cond["features"]])
        model = RandomForestClassifier(n_estimators=200, min_samples_leaf=15, random_state=42)
        model.fit(X, y)
        models[name] = {
            "model": model,
            "features": list(cond["features"]),
            "defaults": {f: (1 if s is None else s[0]) for f, s in cond["features"].items()},
        }
    joblib.dump(models, path)
    return models


if __name__ == "__main__":
    train()
    print("Saved model.joblib")
