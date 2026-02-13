import React, { useState } from "react";
import { login } from "../auth.js";

export default function Login({ onDone }) {
  // Form state.
  const [email, setEmail] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");

  // Submit login and bubble success up.
  async function submit(e) {
    e.preventDefault();
    setErr("");
    try {
      await login(email, pw);
      onDone();
    } catch (ex) {
      setErr(String(ex));
    }
  }

  // Login form UI.
  return (
    <div style={{ maxWidth: 420, margin: "40px auto", fontFamily: "system-ui" }}>
      <h2>MoldGuard Login</h2>
      <p style={{ color: "#555" }}>Sign in with your Cognito account.</p>
      <form onSubmit={submit}>
        <label>Email</label>
        <input value={email} onChange={e=>setEmail(e.target.value)} style={{ width:"100%", padding:10, margin:"6px 0 12px" }} />
        <label>Password</label>
        <input type="password" value={pw} onChange={e=>setPw(e.target.value)} style={{ width:"100%", padding:10, margin:"6px 0 12px" }} />
        <button style={{ padding:10, width:"100%" }}>Login</button>
      </form>
      {err && <pre style={{ whiteSpace:"pre-wrap", color:"crimson" }}>{err}</pre>}
    </div>
  );
}
