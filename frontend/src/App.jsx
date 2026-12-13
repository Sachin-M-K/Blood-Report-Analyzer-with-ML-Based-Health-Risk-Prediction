import { Routes, Route, Navigate } from "react-router-dom";
import Upload from "./pages/Upload.jsx";
import Result from "./pages/Result.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Upload />} />
      <Route path="/result" element={<Result />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
