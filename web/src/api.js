import { getIdToken } from "./auth.js";

// Base API URL from .env.
const API_BASE = import.meta.env.VITE_API_BASE;

// Shared fetch helper that adds auth token.
async function authedFetch(url, opts = {}) {
  const token = await getIdToken();
  const headers = {
    ...(opts.headers || {}),
    "Authorization": token,
    "Content-Type": "application/json"
  };
  const res = await fetch(url, { ...opts, headers });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  return res;
}

// Get newest telemetry row.
export async function getLatest(thingName) {
  const res = await authedFetch(`${API_BASE}/telemetry/latest?thingName=${encodeURIComponent(thingName)}`);
  const text = await res.text();
  try {
    return JSON.parse(text);
  } catch {
    throw new Error("Latest telemetry response was not valid JSON.");
  }
}

// Get telemetry rows for a time window.
export async function getRange(thingName, startIso, endIso) {
  const res = await authedFetch(
    `${API_BASE}/telemetry/range?thingName=${encodeURIComponent(thingName)}&start=${encodeURIComponent(startIso)}&end=${encodeURIComponent(endIso)}`
  );
  return res.json();
}

// Send settings to thing shadow API.
export async function updateShadow(thingName, desired) {
  const res = await authedFetch(`${API_BASE}/shadow/update`, {
    method: "POST",
    body: JSON.stringify({ thingName, desired })
  });
  return res.json();
}
