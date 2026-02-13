import React, { useEffect, useMemo, useState } from "react";
import { Line } from "react-chartjs-2";
import {
  Chart as ChartJS, LineElement, CategoryScale, LinearScale, PointElement, Tooltip, Legend
} from "chart.js";
import { getLatest, getRange } from "../api.js";

// Register chart pieces once.
ChartJS.register(LineElement, CategoryScale, LinearScale, PointElement, Tooltip, Legend);

export default function Dashboard({ thingName }) {
  // Latest one row.
  const [latest, setLatest] = useState(null);
  // Time-series rows.
  const [series, setSeries] = useState([]);
  // Last API error text.
  const [error, setError] = useState("");

  // Load latest + last 6 hours.
  async function refresh() {
    try {
      setError("");
      const l = await getLatest(thingName);
      setLatest(l);

      const end = new Date();
      const start = new Date(end.getTime() - 6 * 60 * 60 * 1000);
      const data = await getRange(thingName, start.toISOString(), end.toISOString());
      setSeries(data);
    } catch (e) {
      setError(e?.message || String(e));
    }
  }

  // Poll every 15 seconds.
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 15000);
    return () => clearInterval(t);
  }, [thingName]);

  // Build chart datasets.
  const chartData = useMemo(() => {
    const labels = series.map(x => x.ts?.slice(11, 19));
    return {
      labels,
      datasets: [
        { label: "RH %", data: series.map(x => Number(x.rh)) },
        { label: "Risk Score", data: series.map(x => Number(x.riskScore)) }
      ]
    };
  }, [series]);

  return (
    <div style={{ fontFamily:"system-ui" }}>
      <h2>Dashboard: {thingName}</h2>
      {/* Show API error if request fails */}
      {error && <p style={{ color: "crimson" }}>API error: {error}</p>}

      {/* Top metric cards */}
      {latest && (
        <div style={{ display:"grid", gridTemplateColumns:"repeat(4, 1fr)", gap:12 }}>
          <Card title="Risk" value={`${latest.riskLevel} (${latest.riskScore})`} />
          <Card title="Humidity" value={`${latest.rh}%`} />
          <Card title="Temp" value={`${latest.tempC}°C`} />
          <Card title="Dew Point" value={`${latest.dewPointC}°C`} />
        </div>
      )}

      {/* Line chart */}
      <div style={{ marginTop: 18 }}>
        <h3>Last 6 hours trend</h3>
        <Line data={chartData} />
      </div>

      {/* Simple advice text */}
      <p style={{ color:"#666", marginTop: 10 }}>
        Tip: If risk is HIGH/SEVERE, turn on bathroom exhaust fan, open window, wipe wet surfaces.
      </p>
    </div>
  );
}

function Card({ title, value }) {
  // Tiny reusable card.
  return (
    <div style={{ border:"1px solid #ddd", borderRadius:12, padding:12 }}>
      <div style={{ fontSize:12, color:"#666" }}>{title}</div>
      <div style={{ fontSize:20, fontWeight:700 }}>{value}</div>
    </div>
  );
}
