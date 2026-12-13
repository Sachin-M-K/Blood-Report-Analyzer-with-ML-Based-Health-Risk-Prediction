import re

# Normal ranges, report spellings and simple advice for each blood test.
# A range is (low, high). None means there is no limit on that side.


def both(low, high):
    return {"male": (low, high), "female": (low, high)}


TESTS = {
    "hemoglobin": {
        "name": "Hemoglobin", "unit": "g/dL",
        "range": {"male": (13, 17), "female": (12, 15.5)},
        "low": "Eat iron-rich foods like spinach, dates, beetroot and lentils, with a vitamin C source such as lemon or amla. Ask a doctor about an iron and B12 test.",
        "high": "Drink enough water and avoid smoking. A very high value needs a doctor's check.",
    },
    "wbc": {
        "name": "White blood cells (WBC)", "unit": "cells/µL",
        "range": both(4000, 11000),
        "low": "Eat a balanced diet with protein, folate and B12, sleep well and avoid infections. See a doctor if it stays low.",
        "high": "Often a sign of infection or inflammation. Rest, drink fluids and see a doctor, especially if you have fever.",
    },
    "platelets": {
        "name": "Platelets", "unit": "cells/µL",
        "range": both(150000, 410000),
        "low": "Eat folate and vitamin C rich foods (papaya, citrus, green vegetables) and avoid alcohol. Low platelets with bleeding or bruising need a doctor quickly.",
        "high": "Stay hydrated and see a doctor to find the cause, such as iron deficiency or inflammation.",
    },
    "glucose": {
        "name": "Fasting glucose", "unit": "mg/dL",
        "range": both(70, 100),
        "low": "Eat regular meals and keep a quick sugar source with you. If you often feel shaky or dizzy, see a doctor.",
        "high": "Cut sugary drinks and sweets, choose whole grains, walk 30 minutes daily and repeat the test. Ask a doctor about an HbA1c test.",
    },
    "hba1c": {
        "name": "HbA1c", "unit": "%",
        "range": both(None, 5.7),
        "low": "",
        "high": "This shows your sugar level over about 3 months. Reduce sugar and refined carbs, exercise daily and follow up with a doctor.",
    },
    "total_cholesterol": {
        "name": "Total cholesterol", "unit": "mg/dL",
        "range": both(None, 200),
        "low": "",
        "high": "Avoid fried and oily food, eat oats, fruits, nuts and vegetables, and exercise regularly.",
    },
    "ldl": {
        "name": "LDL cholesterol", "unit": "mg/dL",
        "range": both(None, 100),
        "low": "",
        "high": "Reduce saturated fat (ghee, butter, red meat), eat more fibre and walk every day.",
    },
    "hdl": {
        "name": "HDL cholesterol", "unit": "mg/dL",
        "range": {"male": (40, None), "female": (50, None)},
        "low": "Exercise regularly, add nuts and fish to your diet and quit smoking.",
        "high": "",
    },
    "triglycerides": {
        "name": "Triglycerides", "unit": "mg/dL",
        "range": both(None, 150),
        "low": "",
        "high": "Cut sweets and alcohol, limit white rice and maida, and stay active every day.",
    },
    "creatinine": {
        "name": "Creatinine", "unit": "mg/dL",
        "range": {"male": (0.7, 1.3), "female": (0.6, 1.1)},
        "low": "Usually harmless and often linked to low muscle mass. Mention it to your doctor.",
        "high": "Drink enough water, avoid protein supplements and painkillers, and see a doctor to check your kidneys.",
    },
    "urea": {
        "name": "Blood urea", "unit": "mg/dL",
        "range": both(15, 45),
        "low": "Often from low protein intake. Eat balanced meals.",
        "high": "Drink more water, reduce heavy protein intake and see a doctor if it stays high.",
    },
    "alt": {
        "name": "ALT (SGPT)", "unit": "U/L",
        "range": both(None, 45),
        "low": "",
        "high": "Avoid alcohol and oily food, keep a healthy weight and see a doctor about your liver.",
    },
    "ast": {
        "name": "AST (SGOT)", "unit": "U/L",
        "range": both(None, 40),
        "low": "",
        "high": "Avoid alcohol and oily food, keep a healthy weight and see a doctor about your liver.",
    },
    "bilirubin": {
        "name": "Total bilirubin", "unit": "mg/dL",
        "range": both(0.1, 1.2),
        "low": "",
        "high": "Avoid alcohol, drink fluids and eat light food. See a doctor, especially if your eyes or skin look yellow.",
    },
    "tsh": {
        "name": "TSH", "unit": "mIU/L",
        "range": both(0.4, 4.0),
        "low": "A low TSH can point to an overactive thyroid. Avoid extra iodine or biotin supplements and see a doctor for a thyroid check.",
        "high": "A high TSH can point to an underactive thyroid. Eat iodine-rich food such as iodised salt and fish, and see a doctor for a thyroid check.",
    },
    "t4": {
        "name": "T4 (thyroxine)", "unit": "µg/dL",
        "range": both(5, 12),
        "low": "A low T4 can go with an underactive thyroid. See a doctor for a thyroid check.",
        "high": "A high T4 can go with an overactive thyroid. Avoid extra iodine supplements and see a doctor for a thyroid check.",
    },
    "crp": {
        "name": "CRP", "unit": "mg/L",
        "range": both(None, 5),
        "low": "",
        "high": "CRP often rises with infection or inflammation. Rest, drink fluids and see a doctor if you have fever or pain.",
    },
    "esr": {
        "name": "ESR", "unit": "mm/hr",
        "range": {"male": (0, 15), "female": (0, 20)},
        "low": "",
        "high": "ESR rises with infection or inflammation. Rest, drink fluids and see a doctor if it stays high.",
    },
    "uric_acid": {
        "name": "Uric acid", "unit": "mg/dL",
        "range": {"male": (3.5, 7.2), "female": (2.6, 6.0)},
        "low": "Usually not a concern. Mention it to your doctor if it stays low.",
        "high": "Drink plenty of water, limit red meat, organ meat, alcohol and sugary drinks.",
    },
}

# How each test is usually written on a report. More specific names come first.
ALIASES = {
    "hba1c": ["hba1c", "a1c"],
    "hemoglobin": ["hemoglobin", "haemoglobin", "hgb", "hb"],
    "wbc": ["total leucocyte count", "total leukocyte count", "total wbc count", "wbc", "tlc"],
    "platelets": ["platelet count", "platelets", "plt"],
    "glucose": ["fasting blood sugar", "fasting glucose", "glucose fasting", "fbs", "glucose"],
    "total_cholesterol": ["total cholesterol", "cholesterol total", "serum cholesterol"],
    "ldl": ["ldl cholesterol", "ldl"],
    "hdl": ["hdl cholesterol", "hdl"],
    "triglycerides": ["triglycerides", "triglyceride"],
    "creatinine": ["serum creatinine", "creatinine"],
    "urea": ["blood urea", "urea"],
    "alt": ["sgpt", "alt", "alanine aminotransferase"],
    "ast": ["sgot", "ast", "aspartate aminotransferase"],
    "bilirubin": ["total bilirubin", "bilirubin total", "bilirubin"],
    "uric_acid": ["uric acid"],
    "tsh": ["thyroid stimulating hormone", "tsh"],
    "t4": ["total t4", "thyroxine", "t4"],
    "crp": ["c-reactive protein", "c reactive protein", "crp"],
    "esr": ["erythrocyte sedimentation rate", "sedimentation rate", "esr"],
}


def normalize(key, value):
    """Reports write cell counts in different units, so bring them to cells/µL."""
    if key == "wbc" and value < 100:          # written as 7.5 (thousands)
        return round(value * 1000)
    if key == "platelets":
        if value < 20:                         # written in lakhs, e.g. 2.5
            return round(value * 100000)
        if value < 1000:                       # written in thousands, e.g. 250
            return round(value * 1000)
    return value


def range_text(low, high):
    if low is None:
        return f"below {high:g}"
    if high is None:
        return f"above {low:g}"
    return f"{low:g} to {high:g}"


# More common tests, used when the report prints no normal range.
# (name pattern, unit, male range, female range, must contain "%")
def same(low, high):
    return (low, high), (low, high)


EXTRA = [
    (r"\brbc\b|red blood cell|red cell count", "10^6/µL", (4.5, 5.9), (4.1, 5.1), False),
    (r"\bhct\b|\bpcv\b|hematocrit|haematocrit", "%", (41, 53), (36, 46), False),
    (r"\bmchc\b", "g/dL", *same(32, 36), False),
    (r"\bmcv\b", "fL", *same(80, 100), False),
    (r"\bmch\b", "pg", *same(27, 33), False),
    (r"\brdw", "%", *same(11.5, 14.5), False),
    (r"neutrophil|\bneu\b", "%", *same(40, 70), True),
    (r"lymphocyte|\blym\b", "%", *same(20, 45), True),
    (r"monocyte|\bmon\b", "%", *same(2, 10), True),
    (r"eosinophil|\beos\b", "%", *same(1, 6), True),
    (r"basophil|\bbas\b", "%", *same(0, 2), True),
    (r"sodium", "mmol/L", *same(135, 145), False),
    (r"potassium", "mmol/L", *same(3.5, 5.1), False),
    (r"chloride", "mmol/L", *same(98, 107), False),
    (r"calcium", "mg/dL", *same(8.5, 10.5), False),
    (r"phosph", "mg/dL", *same(2.5, 4.5), False),
    (r"magnesium", "mg/dL", *same(1.7, 2.2), False),
    (r"albumin", "g/dL", *same(3.5, 5.0), False),
    (r"total protein", "g/dL", *same(6.0, 8.3), False),
    (r"alkaline|\balp\b", "U/L", *same(44, 147), False),
    (r"\bggt\b|gamma", "U/L", *same(None, 55), False),
    (r"\bvldl\b", "mg/dL", *same(None, 30), False),
    (r"vitamin d", "ng/mL", *same(30, 100), False),
    (r"vitamin b12|\bb12\b", "pg/mL", *same(200, 900), False),
    (r"ferritin", "ng/mL", (24, 336), (11, 307), False),
    (r"\biron\b", "µg/dL", (65, 175), (50, 170), False),
    (r"\bbun\b|urea nitrogen", "mg/dL", *same(7, 20), False),
    (r"egfr", "mL/min", *same(90, None), False),
]


def match_key(name):
    """Which of the main tests (TESTS) does this report row name belong to?"""
    name = re.sub(r"glyc\w*\s*h(a)?emoglobin", "hba1c", name.lower())
    if "corpuscular" in name or re.search(r"\bfree\b|\bft[34]\b", name):
        return None
    for key, names in ALIASES.items():
        if any(re.search(r"\b" + re.escape(n) + r"\b", name) for n in names):
            return key
    return None


def standard_range(name, unit, gender):
    """Built-in normal range for a test: (low, high, unit) or None."""
    if re.search(r"mmol|µmol|umol", unit.lower()):
        return None  # our table uses mg/dL style units, so do not guess
    key = match_key(name)
    if key:
        low, high = TESTS[key]["range"][gender]
        return low, high, TESTS[key]["unit"], key
    lower = name.lower()
    for pattern, std_unit, male, female, needs_percent in EXTRA:
        if re.search(pattern, lower) and (not needs_percent or "%" in lower + unit):
            low, high = male if gender == "male" else female
            return low, high, std_unit, None
    return None
