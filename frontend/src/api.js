const API_BASE = "http://localhost:8000";

export async function checkHealth() {
  const response = await fetch(`${API_BASE}/api/health`);
  if (!response.ok) throw new Error("Backend недоступен");
  return response.json();
}

export async function analyzeDocument(formData) {
  const response = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    let message = "Ошибка анализа";
    try {
      const payload = await response.json();
      message = payload.detail || message;
    } catch (_) {}
    throw new Error(message);
  }
  return response.json();
}

// Streams SSE events. Calls onProgress({message, percent}) and resolves with result.
export function analyzeDocumentStream(formData, onProgress) {
  return new Promise(async (resolve, reject) => {
    let response;
    try {
      response = await fetch(`${API_BASE}/api/analyze/stream`, {
        method: "POST",
        body: formData,
      });
    } catch (err) {
      return reject(new Error("Не удалось подключиться к серверу."));
    }

    if (!response.ok) {
      let message = "Ошибка анализа";
      try {
        const payload = await response.json();
        message = payload.detail || message;
      } catch (_) {}
      return reject(new Error(message));
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    const processChunk = (chunk) => {
      buffer += chunk;
      const parts = buffer.split("\n\n");
      buffer = parts.pop(); // last part may be incomplete
      for (const part of parts) {
        if (!part.trim()) continue;
        const eventMatch = part.match(/^event: (\w+)/m);
        const dataMatch = part.match(/^data: (.+)/ms);
        if (!eventMatch || !dataMatch) continue;
        const event = eventMatch[1];
        let data;
        try {
          data = JSON.parse(dataMatch[1]);
        } catch (_) {
          continue;
        }
        if (event === "progress") {
          onProgress?.(data);
        } else if (event === "result") {
          resolve(data);
        } else if (event === "error") {
          reject(new Error(data.detail || "Ошибка анализа"));
        }
      }
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        processChunk(decoder.decode(value, { stream: true }));
      }
    } catch (err) {
      reject(new Error("Соединение прервано во время анализа."));
    }
  });
}
