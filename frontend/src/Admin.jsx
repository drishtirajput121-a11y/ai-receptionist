import { useEffect, useState } from "react";
import { api } from "./api.js";

export default function Admin() {
  const [rows, setRows] = useState([]);
  const [tab, setTab] = useState("pending");
  const [error, setError] = useState("");
  const load = () => api("admin/reservations").then(d => { setRows(d); setError(""); }).catch(e => setError(e.message));
  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);
  const decide = (id, action) =>
    api(`admin/reservations/${id}/${action}`, { method: "POST" }).then(load).catch(e => setError(e.message));
  const shown = rows.filter(r => (r.status === "pending") === (tab === "pending"));

  return (
    <main className="mx-auto max-w-5xl px-5 py-10">
      <h1 className="font-display text-3xl">Hotel Admin Dashboard</h1>
        <>
          <div className="my-5 flex gap-5">
            {["pending", "history"].map(t => (
              <button key={t} onClick={() => setTab(t)} className={`capitalize ${tab === t ? "border-b-4 border-marigold" : ""}`}>{t}</button>
            ))}
          </div>
          {error && <p role="alert" className="mb-3 text-red-700">{error}</p>}
          <div className="overflow-x-auto rounded bg-white">
            <table className="w-full text-left text-sm">
              <thead><tr>{["Guest", "Phone", "Check-in", "Check-out", "Room", "Guests", "Quote", "Status"].map(h => <th key={h} className="p-3">{h}</th>)}</tr></thead>
              <tbody>
                {shown.map(r => (
                  <tr key={r.id} className="border-t">
                    {[r.guest_name, r.phone, r.check_in, r.check_out, r.room_type, r.guests, `₹${r.quoted_price.toLocaleString("en-IN")}`].map((v, i) => <td key={i} className="p-3">{v}</td>)}
                    <td className="whitespace-nowrap p-3">
                      {r.status !== "pending" ? <span className="capitalize">{r.status}</span> : <>
                        <button onClick={() => decide(r.id, "approve")} className="mr-2 rounded bg-lagoon px-3 py-1 text-white">Approve</button>
                        <button onClick={() => decide(r.id, "reject")} className="rounded border px-3 py-1">Reject</button>
                      </>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!shown.length && <p className="p-4">{tab === "pending" ? "No pending requests. New ones appear here automatically." : "No decided requests yet."}</p>}
          </div>
        </>
    </main>
  );
}
