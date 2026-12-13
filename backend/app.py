import base64
import io
import json
import os
import re

import joblib
import pdfplumber
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

import train_model
from reference import TESTS, match_key, normalize, standard_range

load_dotenv()
app = Flask(__name__)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB

MODEL_FILE = "model.joblib"
models = joblib.load(MODEL_FILE) if os.path.exists(MODEL_FILE) else {}
if set(models) != set(train_model.CONDITIONS):  # missing or from an older version
    models = train_model.train(MODEL_FILE)

# What each risk model needs from the report.
NEEDS = {
    "Diabetes": "fasting glucose or HbA1c",
    "Heart disease": "total cholesterol, LDL, HDL or triglycerides",
    "Thyroid disorders": "TSH or T4",
    "Kidney disease": "creatinine or urea",
    "Liver disease": "ALT, AST or bilirubin",
    "Infection": "WBC, CRP or ESR",
    "Anemia": "hemoglobin",
}

SAMPLE_VALUES = {
    "hemoglobin": 10.2, "wbc": 7600, "platelets": 245000, "glucose": 118,
    "hba1c": 6.1, "total_cholesterol": 215, "ldl": 165, "hdl": 38,
    "triglycerides": 180, "creatinine": 0.9, "urea": 28, "alt": 32,
    "ast": 29, "bilirubin": 0.8, "uric_acid": 5.4,
    "tsh": 5.8, "t4": 8.5, "crp": 2.0, "esr": 10,
}


def number(x):
    if isinstance(x, bool):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ---------- Gemini ----------

LAST_ERROR = ""
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"
chosen_model = os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
thinking_off = True  # switching "thinking" off makes answers much faster


def find_model(key):
    """Ask Google which models this key can use and pick the newest stable Flash one."""
    reply = requests.get(GEMINI_URL, params={"key": key, "pageSize": 200}, timeout=30)
    reply.raise_for_status()
    names = [
        m["name"].split("/")[-1]
        for m in reply.json().get("models", [])
        if "generateContent" in m.get("supportedGenerationMethods", [])
    ]

    def version(name):
        found = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
        return float(found.group(1)) if found else 0

    skip = r"image|tts|live|audio|embed|thinking|robotics|computer|exp|preview|lite|latest"
    for pool in (
        [n for n in names if "flash" in n and not re.search(skip, n)],
        [n for n in names if "flash" in n],
        [n for n in names if n.startswith("gemini")],
    ):
        if pool:
            return max(pool, key=version)
    return None


def ask_json(parts):
    """Send a request to Gemini and get JSON back (None if anything fails)."""
    global LAST_ERROR, chosen_model, thinking_off
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    LAST_ERROR = ""
    looked_up = False
    try:
        for _ in range(3):
            config = {"responseMimeType": "application/json"}
            if thinking_off:
                config["thinkingConfig"] = {"thinkingBudget": 0}
            reply = requests.post(
                f"{GEMINI_URL}/{chosen_model}:generateContent", params={"key": key},
                json={"contents": [{"parts": parts}], "generationConfig": config}, timeout=60,
            )
            if reply.status_code == 404 and not looked_up:
                looked_up = True  # the model name is not available to this key
                found = find_model(key)
                if not found:
                    raise RuntimeError("This API key has no Gemini model that can generate content.")
                chosen_model = found
                print("Using Gemini model:", chosen_model)
                continue
            if reply.status_code == 400 and thinking_off and "thinking" in (reply.text or "").lower():
                thinking_off = False  # this model does not accept that setting
                continue
            reply.raise_for_status()
            return json.loads(reply.json()["candidates"][0]["content"]["parts"][0]["text"])
        raise RuntimeError("Gemini did not give an answer.")
    except Exception as error:
        LAST_ERROR = str(error).replace(key, "***")[:300]
        print("Gemini error:", LAST_ERROR)
        return None


# ---------- Step 1: read every test from the report ----------

def gemini_read(data, mime, gender):
    prompt = (
        "Read this blood test report. Return only JSON like "
        '{"tests": [{"name": "Hemoglobin", "value": 12.5, "unit": "g/dL", "ref_low": 11.0, "ref_high": 16.0}]}. '
        "Include every test that has a numeric result, in the order shown. "
        "Use the normal range printed on the report: for 'up to 15' or '<200' set only ref_high, "
        "for '>40' set only ref_low, and use null when no range is printed. Keep each unit as printed. "
        'For each test also give "key": one of ' + json.dumps(list(TESTS)) + ' when it is exactly that test '
        "(total counts only, never a percentage or ratio, and HbA1c is not hemoglobin), otherwise null. "
        f"Also give typical_low and typical_high: the typical adult normal range for a {gender} in the same unit, "
        "only for tests with no printed range (otherwise null)."
    )
    parts = [
        {"text": prompt},
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}},
    ]
    out = ask_json(parts)
    rows = []
    for t in (out or {}).get("tests", []):
        value = number(t.get("value"))
        if value is None or not t.get("name"):
            continue
        rows.append({
            "name": str(t["name"]).strip(), "value": value, "unit": str(t.get("unit") or "").strip(),
            "low": number(t.get("ref_low")), "high": number(t.get("ref_high")),
            "est_low": number(t.get("typical_low")), "est_high": number(t.get("typical_high")),
            "key": t.get("key") if t.get("key") in TESTS else None,
        })
    return rows


def pdf_text(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


LINE = re.compile(r"^([A-Za-z][A-Za-z0-9 ()%#/,.+\-]*?)\s+(\d+(?:\.\d+)?)(?:\s+(.*))?$")
RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)")
UPTO = re.compile(r"(?:up\s*to|below|<|less than)\s*(\d+(?:\.\d+)?)", re.I)
ABOVE = re.compile(r"(?:above|>|more than)\s*(\d+(?:\.\d+)?)", re.I)


def parse_lines(text):
    """Offline reader for text PDFs: 'name  value  unit  range' on one line."""
    rows = []
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if not m:
            continue
        name, value, rest = m.group(1).strip(), float(m.group(2)), m.group(3) or ""
        low = high = None
        if r := RANGE.search(rest):
            low, high = float(r.group(1)), float(r.group(2))
        elif u := UPTO.search(rest):
            high = float(u.group(1))
        elif a := ABOVE.search(rest):
            low = float(a.group(1))
        if low is None and high is None and not standard_range(name, "", "male"):
            continue  # not a result line
        first = rest.split()[0] if rest.split() else ""
        unit = first if re.match(r"^(10\^\S+|[A-Za-z%µ/]\S*)$", first) and not UPTO.match(first) else ""
        rows.append({"name": name, "value": value, "unit": unit, "low": low, "high": high})
    return rows


# ---------- Step 2: decide the normal range and status ----------

def range_text(low, high, unit=""):
    if low is None and high is None:
        return "-"
    if low is None:
        text = f"below {high:g}"
    elif high is None:
        text = f"above {low:g}"
    else:
        text = f"{low:g} to {high:g}"
    return f"{text} {unit}".strip()


def build_rows(raw, gender):
    rows = []
    for r in raw:
        key = r.get("key") or match_key(r["name"])
        row = {**r, "key": key, "source": "report"}
        if r["low"] is None and r["high"] is None:
            std = None
            if key and not re.search(r"mmol|µmol|umol", r["unit"].lower()):
                low, high = TESTS[key]["range"][gender]
                std = (low, high, TESTS[key]["unit"], key)
            std = std or standard_range(r["name"], r["unit"], gender)
            if std:
                row["low"], row["high"], std_unit, _ = std
                row["source"] = "standard"
                if row["key"] in ("wbc", "platelets"):
                    row["value"] = normalize(row["key"], r["value"])
                    row["unit"] = std_unit
            elif r.get("est_low") is not None or r.get("est_high") is not None:
                row["low"], row["high"], row["source"] = r.get("est_low"), r.get("est_high"), "estimated"
            else:
                row["source"] = "none"
        rows.append(row)

    for row in rows:
        low, high, value = row["low"], row["high"], row["value"]
        if low is None and high is None:
            row["status"] = "Unknown"
        elif low is not None and value < low:
            row["status"] = "Low"
        elif high is not None and value > high:
            row["status"] = "High"
        else:
            row["status"] = "Normal"
        row["range"] = range_text(low, high, row["unit"] if row["source"] != "report" else "")
        row["advice"] = ""
        test = TESTS.get(row["key"]) if row["key"] else None
        if test and row["status"] in ("Low", "High"):
            row["advice"] = test["low" if row["status"] == "Low" else "high"]
    return rows


# ---------- Step 3: ML risk scores and pattern insights ----------

def usable(row):
    """Skip values in units the models were not built for."""
    unit = row["unit"].lower()
    if re.search(r"mmol|µmol|umol", unit):
        return False
    if row["key"] == "crp" and "mg/dl" in unit:
        return False
    if row["key"] == "t4" and "ng/dl" in unit:  # that is free T4
        return False
    return True


def predict_risks(rows, gender):
    values = {"sex": 1 if gender == "male" else 0}
    for r in rows:
        if r["key"] and usable(r):
            values.setdefault(r["key"], normalize(r["key"], r["value"]))
    scored, missing = [], []
    for name in train_model.CONDITIONS:
        m = models[name]
        if not any(f in values for f in m["features"] if f != "sex"):
            missing.append({"name": name, "percent": None, "level": "Not enough data", "needs": NEEDS[name]})
            continue
        row = [values.get(f, m["defaults"][f]) for f in m["features"]]
        percent = round(float(m["model"].predict_proba([row])[0][1]) * 100)
        level = "Low" if percent < 35 else "Medium" if percent < 65 else "High"
        scored.append({"name": name, "percent": percent, "level": level})
    return sorted(scored, key=lambda r: -r["percent"]) + missing


def insights(rows, risks, gender):
    """Summary, advice for odd values and possible health issues from the whole pattern."""
    odd = [r for r in rows if r["status"] in ("Low", "High")]
    if not odd:
        return "Every value with a known range is normal.", {}, []
    data = [{"name": r["name"], "value": r["value"], "unit": r["unit"], "status": r["status"], "range": r["range"]} for r in rows]
    prompt = (
        f"A {gender} patient has these blood test results (JSON): {json.dumps(data)}. "
        "Return only JSON: {\"summary\": three calm sentences in simple words, "
        "\"advice\": {\"<test name>\": one short diet or lifestyle tip, only for Low or High tests}, "
        "\"issues\": [{\"name\": possible health issue, \"likelihood\": \"Low\" or \"Medium\" or \"High\", "
        "\"because\": [test names], \"note\": one short sentence}]}. "
        "Look at the pattern of all values together. Base issues only on the values given, give at most 5, "
        "do not diagnose, do not name medicines, and tell the patient to consult a doctor in the summary."
    )
    out = ask_json([{"text": prompt}])
    if not out:
        names = "; ".join(f"{r['name']} is {r['status'].lower()}" for r in odd)
        return f"Some values are outside the normal range: {names}. Please talk to a doctor about these.", {}, []
    advice = {str(k): str(v) for k, v in (out.get("advice") or {}).items()}
    issues = []
    for i in out.get("issues") or []:
        if isinstance(i, dict) and i.get("name") and i.get("likelihood") in ("Low", "Medium", "High"):
            issues.append({
                "name": str(i["name"]), "likelihood": i["likelihood"],
                "because": [str(b) for b in (i.get("because") or [])][:6], "note": str(i.get("note") or ""),
            })
    return str(out.get("summary") or "").strip(), advice, issues[:5]


GENERIC_ADVICE = "Talk to your doctor about this value."


def analyze(raw, gender):
    """Fast part: ranges, statuses and ML scores. Gemini's pattern insights load afterwards."""
    rows = build_rows(raw, gender)
    risks = predict_risks(rows, gender)
    odd = [r for r in rows if r["status"] in ("Low", "High")]
    pending = bool(os.getenv("GEMINI_API_KEY")) and bool(odd)
    for r in rows:
        r["advice_pending"] = False
        if r["status"] in ("Low", "High") and not r["advice"]:
            r["advice_pending"] = pending
            r["advice"] = "" if pending else GENERIC_ADVICE
    if odd:
        summary = "Some values are outside the normal range. Please talk to a doctor about them."
    else:
        summary = "Every value with a known range is normal."
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("Normal", "Unknown")}
    return {
        "gender": gender,
        "rows": [{k: r[k] for k in ("name", "value", "unit", "range", "status", "source", "advice", "advice_pending")} for r in rows],
        "normal": counts["Normal"],
        "unknown": counts["Unknown"],
        "abnormal": len(rows) - counts["Normal"] - counts["Unknown"],
        "risks": risks,
        "issues": [],
        "summary": summary,
        "pending": pending,
    }


# ---------- Routes ----------

@app.get("/api/ping")
def ping():
    return jsonify(app="blood-report-analyzer", gemini_key=bool(os.getenv("GEMINI_API_KEY")))


@app.post("/api/analyze")
def analyze_report():
    gender = "female" if request.form.get("gender") == "female" else "male"

    if request.form.get("sample") == "true":
        raw = [{"name": TESTS[k]["name"], "value": v, "unit": TESTS[k]["unit"], "low": None, "high": None}
               for k, v in SAMPLE_VALUES.items()]
        return jsonify(analyze(raw, gender))

    file = request.files.get("file")
    if not file:
        return jsonify(error="Please choose a report file."), 400

    data = file.read()
    mime = file.mimetype or ""
    has_key = bool(os.getenv("GEMINI_API_KEY"))
    if mime != "application/pdf" and not mime.startswith("image/"):
        return jsonify(error="Please upload a PDF, PNG or JPG file."), 400
    if mime.startswith("image/") and not has_key:
        return jsonify(error="Reading images needs a GEMINI_API_KEY in backend/.env."), 422

    raw = gemini_read(data, mime, gender) if has_key else []
    if not raw and mime == "application/pdf":
        raw = parse_lines(pdf_text(data))  # offline fallback for text PDFs
    if not raw:
        reason = f" Gemini said: {LAST_ERROR}" if has_key and LAST_ERROR else ""
        return jsonify(error="No test results were found in this file." + reason), 422
    return jsonify(analyze(raw, gender))


@app.post("/api/insights")
def insights_route():
    body = request.get_json(silent=True) or {}
    gender = "female" if body.get("gender") == "female" else "male"
    summary, advice, issues = insights(body.get("rows") or [], [], gender)
    return jsonify(summary=summary, advice=advice, issues=issues)


if __name__ == "__main__":
    app.run(port=5001, debug=True)
