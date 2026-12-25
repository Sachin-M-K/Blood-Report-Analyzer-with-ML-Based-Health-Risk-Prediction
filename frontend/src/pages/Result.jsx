import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

const GENERIC = "Talk to your doctor about this value.";

const SOURCE = {
  report: "from your report",
  standard: "standard range",
  estimated: "estimated range",
  none: "no range available",
};  
 
export default function Result() {
  const { state } = useLocation();
  const [result, setResult] = useState(state?.result);
  const [thinking, setThinking] = useState(Boolean(state?.result?.pending));
  const started = useRef(false);

  // The table shows right away. The summary, advice and possible issues arrive a moment later.
  useEffect(() => {
    const first = state?.result;
    if (!first?.pending || started.current) return;
    started.current = true;
    const finish = (extra, advice) =>
      setResult((d) => ({
        ...d,
        ...extra,
        rows: d.rows.map((row) =>
          row.advice_pending ? { ...row, advice_pending: false, advice: advice[row.name] || GENERIC } : row
        ),
      }));
    fetch("/api/insights", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ gender: first.gender, rows: first.rows }),
    })
      .then((res) => res.json())
      .then((x) => finish({ summary: x.summary || first.summary, issues: x.issues || [] }, x.advice || {}))
      .catch(() => finish({}, {}))
      .finally(() => setThinking(false));
  }, [state]);

  // Opened directly (or refreshed) with no report: send the user back to upload.
  if (!result) return <Navigate to="/" replace />;

  const { rows = [], risks = [], issues = [], summary = "", normal = 0, abnormal = 0, unknown = 0, gender = "" } = result;

  const allNormal = abnormal === 0;
  // Only Medium and High risks are shown. Low scores and missing data stay hidden.
  const shownRisks = risks.filter((x) => x.percent !== null && x.level !== "Low");

  return (
    <main className="page result">
      <Link to="/" className="back">
        Analyze another report
      </Link>

      <h1>Your report</h1>
      <p className="count">
        <strong>{normal}</strong> of {rows.length} values are normal.{" "}
        {abnormal > 0 ? (
          <span className="flag">{abnormal} need attention.</span>
        ) : (
          <span className="good">Nothing needs attention.</span>
        )}
        {unknown > 0 && <span className="muted"> {unknown} had no range to compare with.</span>}
      </p>
      <p className="summary">{summary}</p>

      {allNormal && (
        <div className="compliment">
          <strong>Well done, your results look great!</strong>
          <p>
            Every value with a known range is in the normal range. Keep up your healthy habits: balanced
            meals, regular exercise, enough water and good sleep.
          </p>
        </div>
      )}

      <h2>Values and what to do</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Test</th>
              <th>Your value</th>
              <th>Normal range ({gender})</th>
              <th>Status</th>
              <th>What to do</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className={r.status === "Low" || r.status === "High" ? "odd" : ""}>
                <td>{r.name}</td>
                <td>
                  {r.value.toLocaleString()} {r.unit}
                </td>
                <td>
                  {r.range}
                  <span className="src">{SOURCE[r.source]}</span>
                </td>
                <td>
                  <span className={`chip ${r.status.toLowerCase()}`}>{r.status}</span>
                </td>
                <td>{r.advice_pending ? "Getting advice..." : r.advice || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {thinking && <p className="muted">Looking at the pattern of your values...</p>}

      {issues.length > 0 && (
        <>
          <h2>Possible health issues from your results</h2>
          <ul className="issues">
            {issues.map((x, i) => (
              <li key={i}>
                <div className="risk-head">
                  <span>{x.name}</span>
                  <span className={`chip r-${x.likelihood.toLowerCase()}`}>{x.likelihood} likelihood</span>
                </div>
                {x.because.length > 0 && <p className="because">Based on: {x.because.join(", ")}</p>}
                {x.note && <p>{x.note}</p>}
              </li>
            ))}
          </ul>
        </>
      )}

      {!allNormal && shownRisks.length > 0 && (
        <>
          <h2>Machine learning risk scores</h2>
          <ul className="risks">
            {shownRisks.map((x) => (
              <li key={x.name}>
                <div className="risk-head">
                  <span>{x.name}</span>
                  <span className={`chip r-${x.level.toLowerCase()}`}>
                    {x.level} ({x.percent}%)
                  </span>
                </div>
                <div className="bar">
                  <div className={`fill r-${x.level.toLowerCase()}`} style={{ width: `${x.percent}%` }} />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      <p className="note">
        Ranges marked "estimated" are typical adult values, and the health issues are hints based on the
        pattern of your values. This is not a diagnosis, so please talk to a doctor about any abnormal value.
      </p>
    </main>
  );
}
