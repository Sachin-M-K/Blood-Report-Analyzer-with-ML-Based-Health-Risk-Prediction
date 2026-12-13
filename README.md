# Blood Report Analyzer

Upload a blood report (PDF or image). Page 1 takes the file, page 2 (`/result`) shows
every value as Normal, Low or High with what to do, plus a machine learning risk
estimate for diabetes, heart disease, kidney disease, liver disease and anemia.

## Run the backend (terminal 1)

    cd backend
    python -m venv venv
    venv\Scripts\activate          (Windows)   or   source venv/bin/activate
    pip install -r requirements.txt
    copy .env.example .env         (then paste your GEMINI_API_KEY)
    python app.py

Check it: open http://localhost:5001/api/ping, it must show {"app":"blood-report-analyzer", ...}.
The backend uses port 5001 so it does not clash with other Flask projects on 5000.

The model trains itself on first start and is saved as `model.joblib`.

## Run the frontend (terminal 2)

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173

## How it reads a report

1. Gemini reads every test row (name, value, unit and the printed range) from any PDF or image,
   so any layout and any set of tests works, even just 5 values.
2. Normal range: the range printed on the report is used first. If there is none, a built-in table
   of about 50 common tests is used. If the test is not in the table, Gemini gives a typical adult
   range and the page marks it "estimated". If nothing is known the status is Unknown.
3. Every value is marked Low, Normal or High (this check is plain code, not the AI).
4. Possible health issues come from Gemini looking at the whole pattern of abnormal values.
   Random Forest risk scores are added for diabetes, heart, kidney, liver and anemia when the
   needed tests are present.

## Notes

- A GEMINI_API_KEY is needed for images and for reading unusual layouts. Without it, text PDFs
  still work using a simple line reader, and "Try a sample report" works, but no health issues
  or estimated ranges are shown.
- Units: the built-in ranges assume mg/dL style units. Values in mmol/L are only judged when the
  report prints its own range.
- The ML models train on rows generated from clinical thresholds (no dataset download). To use
  real data, replace `sample()` and `rule()` in `backend/train_model.py`.
- This is a learning project, not a medical device. It does not give a diagnosis.
