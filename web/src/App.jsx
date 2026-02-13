import React, { useEffect, useState } from "react";
import { configureAuth, whoami, logout } from "./auth.js";
import Login from "./components/Login.jsx";
import Dashboard from "./components/Dashboard.jsx";
import Settings from "./components/Settings.jsx";

// Setup Amplify auth once.
configureAuth();

export default function App() {
  // Logged-in user object.
  const [user, setUser] = useState(null);
  // Current thing target.
  const [thingName, setThingName] = useState(import.meta.env.VITE_THING_NAME || "MoldGuardBathroom01");

  // Reload current auth user.
  async function refreshUser() {
    const u = await whoami();
    setUser(u);
  }

  // Check login when page loads.
  useEffect(() => { refreshUser(); }, []);

  // If not logged in, show login page.
  if (!user) return <Login onDone={refreshUser} />;

  // Main app UI.
  return (
    <div style={{ maxWidth: 980, margin: "24px auto", padding: 12 }}>
      <div style={{ display:"flex", justifyContent:"space-between", alignItems:"center" }}>
        <h1>MoldGuard</h1>
        <button onClick={async()=>{ await logout(); await refreshUser(); }}>Logout</button>
      </div>

      <div style={{ margin:"10px 0" }}>
        <label>Thing Name: </label>
        <input value={thingName} onChange={e=>setThingName(e.target.value)} style={{ padding:8, width: 320 }} />
      </div>

      <Dashboard thingName={thingName} />
      <Settings thingName={thingName} />
    </div>
  );
}
