const API_BASE = "http://localhost:8000";

export async function checkHealth() {
  const response = await fetch(`${API_BASE}/api/health`);
  if (!response.ok) {
    throw new Error("Backend недоступен");
  }
  return response.json();
}

export async function analyzeDocument(formData) {
  const response = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    body: formData
  });

  if (!response.ok) {
    let message = "Ошибка анализа";
    try {
      const payload = await response.json();
      message = payload.detail || message;
    } catch (_err) {
      // ignore JSON parse error
    }
    throw new Error(message);
  }

  return response.json();
}
