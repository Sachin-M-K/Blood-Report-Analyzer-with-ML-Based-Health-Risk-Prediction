import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

// Phone photos can be several MB. A 2000px JPEG is plenty to read and uploads much faster.
async function shrink(file) {
  if (!file.type.startsWith("image/")) return file;
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, 2000 / Math.max(bitmap.width, bitmap.height));
    if (scale === 1 && file.size < 1_000_000) return file;
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    return new File([blob], "report.jpg", { type: "image/jpeg" });
  } catch {
    return file;
  }
}

export default function Upload() {
  const navigate = useNavigate();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [gender, setGender] = useState("male");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const pick = (f) => {
    if (!f) return;
    if (!/pdf|png|jpe?g/i.test(f.type)) {
      setError("This file type is not supported. Choose a PDF, PNG or JPG.");
      return;
    }
    setError("");
    setFile(f);
  };

  const analyze = async (useSample) => {
    setLoading(true);
    setError("");
    const form = new FormData();
    form.append("gender", gender);
    if (useSample) form.append("sample", "true");

    try {
      if (!useSample) form.append("file", await shrink(file));
      const res = await fetch("/api/analyze", { method: "POST", body: form });
      const text = await res.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch {
        throw new Error(
          `The server answered with an error page (status ${res.status}). Another app may be using port 5001. Open http://localhost:5001/api/ping to check.`
        );
      }
      if (!res.ok) throw new Error(data.error || "Something went wrong.");
      navigate("/result", { state: { result: data } });
    } catch (e) {
      setError(
        e.message === "Failed to fetch"
          ? "Cannot reach the server. Start the Flask backend (python app.py in the backend folder)."
          : e.message
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="page upload">
      <h1>Drop your blood report</h1>
      <p className="lead">
        We read each value, mark what is normal and what is not, and estimate your risk for
        common conditions.
      </p>

      <div
        className={`dropzone ${dragging ? "dragging" : ""} ${file ? "filled" : ""}`}
        onClick={() => inputRef.current.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pick(e.dataTransfer.files[0]);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current.click()}
      >
        <svg className="drop" viewBox="0 0 100 130" aria-hidden="true">
          <path d="M50 6 C50 6 14 52 14 82 a36 36 0 0 0 72 0 C86 52 50 6 50 6 Z" />
        </svg>
        <div className="drop-text">
          {file ? (
            <>
              <strong>{file.name}</strong>
              <span>Click to choose a different file</span>
            </>
          ) : (
            <>
              <strong>Drag a PDF or image here</strong>
              <span>or click to select a file</span>
            </>
          )}
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          hidden
          onChange={(e) => pick(e.target.files[0])}
        />
      </div>

      <div className="options">
        <label htmlFor="gender">Gender (normal ranges differ)</label>
        <select id="gender" value={gender} onChange={(e) => setGender(e.target.value)}>
          <option value="male">Male</option>
          <option value="female">Female</option>
        </select>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="actions">
        <button className="primary" disabled={!file || loading} onClick={() => analyze(false)}>
          {loading ? "Analyzing..." : "Analyze report"}
        </button>
        <button className="link" disabled={loading} onClick={() => analyze(true)}>
          Try a sample report
        </button>
      </div>

      <p className="note">
        This tool gives general information, not a diagnosis. Always talk to a doctor about your
        results.
      </p>
    </main>
  );
}
