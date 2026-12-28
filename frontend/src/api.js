const API_BASE = import.meta.env.VITE_API_BASE || '';

async function handleResponse(res) {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = data.detail;
    } catch {
      // keep default message
    }
    throw new Error(msg);
  }
  return res.json();
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  return handleResponse(res);
}

export async function fetchSamples() {
  const res = await fetch(`${API_BASE}/api/samples`);
  return handleResponse(res);
}

export async function lookupTicker(ticker) {
  const res = await fetch(`${API_BASE}/api/ticker/${encodeURIComponent(ticker)}`);
  return handleResponse(res);
}

export async function analyzeSample(sampleId, enableSearch = true) {
  const res = await fetch(
    `${API_BASE}/api/analyze/sample/${encodeURIComponent(sampleId)}?enable_search=${enableSearch}`,
    { method: 'POST' }
  );
  return handleResponse(res);
}

export async function analyzeUpload(formData) {
  const res = await fetch(`${API_BASE}/api/analyze/upload`, {
    method: 'POST',
    body: formData,
  });
  return handleResponse(res);
}

export async function askFiling(payload) {
  const res = await fetch(`${API_BASE}/api/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function analyzeSecUrl(payload) {
  const res = await fetch(`${API_BASE}/api/analyze/sec-url`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function benchmarkCache(payload) {
  const res = await fetch(`${API_BASE}/api/benchmark/cache`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function saveSnapshot(analysisId, sampleId) {
  const qs = sampleId ? `?sample_id=${encodeURIComponent(sampleId)}` : '';
  const res = await fetch(
    `${API_BASE}/api/snapshots/save/${encodeURIComponent(analysisId)}${qs}`,
    { method: 'POST' }
  );
  return handleResponse(res);
}

export async function generateVoiceDebate(payload) {
  const res = await fetch(`${API_BASE}/api/debate/audio`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function fetchDebateAudio(analysisId) {
  const res = await fetch(`${API_BASE}/api/debate/audio/${encodeURIComponent(analysisId)}`, {
    method: 'POST',
  });
  return handleResponse(res);
}

export async function allocatePortfolio(payload) {
  const res = await fetch(`${API_BASE}/api/allocate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function fetchAnalysis(analysisId) {
  const res = await fetch(`${API_BASE}/api/analyses/${encodeURIComponent(analysisId)}`);
  return handleResponse(res);
}
