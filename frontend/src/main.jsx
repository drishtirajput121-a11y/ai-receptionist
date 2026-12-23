import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Guest from "./Guest.jsx";
import Admin from "./Admin.jsx";
import { api, button } from "./api.js";
import "./index.css";

function App() {
  const [user, setUser] = useState(null);
  const [form, setForm] = useState({ username: "", password: "" });
  const [signup, setSignup] = useState(false);
  const [message, setMessage] = useState("");
  const load = () => api("me").then(setUser).catch(e => setMessage(e.message));
  useEffect(() => { if (localStorage.getItem("token")) load(); }, []);

  async function submit(e) {
    e.preventDefault(); setMessage("Please wait. The server can take a minute to wake up.");
    try {
      const body = JSON.stringify(form);
      if (signup) await api("register", { method: "POST", body });
      const { access } = await api("login", { method: "POST", body });
      localStorage.setItem("token", access);
      await load(); setMessage("");
    } catch (err) { setMessage(err.message); }
  }

  if (user) return (
    <>
      <header className="flex justify-end gap-4 p-4 text-sm">
        <span>{user.username}</span>
        <button className="underline" onClick={() => { localStorage.removeItem("token"); location.reload(); }}>Log out</button>
      </header>
      {user.is_admin ? <Admin /> : <Guest />}
    </>
  );
  return (
    <form onSubmit={submit} className="mx-auto flex max-w-xs flex-col gap-3 px-5 py-20">
      <h1 className="font-display text-3xl">Lotus Stays</h1>
      {["username", "password"].map(f => (
        <input key={f} required type={f === "password" ? "password" : "text"} aria-label={f} placeholder={f === "password" ? "Password (8+ characters)" : "Username"}
          value={form[f]} onChange={e => setForm({ ...form, [f]: e.target.value })} className="rounded border bg-white px-3 py-2" />
      ))}
      <button className={button}>{signup ? "Create account" : "Log in"}</button>
      <button type="button" className="text-sm underline" onClick={() => setSignup(!signup)}>
        {signup ? "I already have an account" : "New guest? Create an account"}
      </button>
      <p role="status">{message}</p>
    </form>
  );
}
createRoot(document.getElementById("root")).render(<App />);
