import React, { useState } from "react";
import { updateShadow } from "../api.js";

export default function Settings({ thingName }) {
  // Local settings form values.
  const [alertRhThreshold, setAlert] = useState(70);
  const [severeRhThreshold, setSevere] = useState(80);
  const [minHighMinutes, setMinMins] = useState(30);
  const [msg, setMsg] = useState("");

  // Send settings to cloud shadow API.
  async function save() {
    setMsg("");
    const desired = { alertRhThreshold, severeRhThreshold, minHighMinutes };
    const res = await updateShadow(thingName, desired);
    setMsg(JSON.stringify(res));
  }

  // Settings form UI.
  return (
    <div style={{ marginTop: 20, fontFamily:"system-ui" }}>
      <h3>Device Settings (IoT Shadow)</h3>

      <Field label="Alert RH Threshold (%)">
        <input type="number" value={alertRhThreshold} onChange={e=>setAlert(Number(e.target.value))} />
      </Field>

      <Field label="Severe RH Threshold (%)">
        <input type="number" value={severeRhThreshold} onChange={e=>setSevere(Number(e.target.value))} />
      </Field>

      <Field label="Minutes before alert (HIGH)">
        <input type="number" value={minHighMinutes} onChange={e=>setMinMins(Number(e.target.value))} />
      </Field>

      <button onClick={save} style={{ padding:10 }}>Save to Device</button>
      {msg && <pre style={{ whiteSpace:"pre-wrap" }}>{msg}</pre>}
    </div>
  );
}

function Field({ label, children }) {
  // Small label/input row component.
  return (
    <div style={{ display:"flex", justifyContent:"space-between", margin:"10px 0", maxWidth: 420 }}>
      <label>{label}</label>
      {children}
    </div>
  );
}
