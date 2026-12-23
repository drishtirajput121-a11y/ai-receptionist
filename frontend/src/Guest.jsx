import { useEffect, useRef, useState } from "react";
import { RetellWebClient } from "retell-client-js-sdk";
import { api } from "./api.js";

export default function Guest() {
  const [state, setState] = useState("idle");
  const [error, setError] = useState("");
  const [rooms, setRooms] = useState([]);
  const [place, setPlace] = useState("Kasol");
  const client = useRef(null);
  const [requests, setRequests] = useState([]);

  useEffect(() => {
    const load = () => api("my-reservations").then(setRequests).catch(() => {});
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    api("rooms").then(setRooms).catch(() => setError("Room prices could not load."));
    return () => client.current?.stopCall();
  }, []);

  async function start() {
    setState("connecting"); setError("");
    const fail = () => { client.current?.stopCall(); setState("idle"); setError("The call failed. Allow microphone access and try again."); };
    try {
      const c = await api("web-call", { method: "POST" });
      client.current = new RetellWebClient();
      client.current.on("call_started", () => setState("live"));
      client.current.on("call_ended", () => setState("idle"));
      client.current.on("error", fail);
      await client.current.startCall({ callId: c.call_id, accessToken: c.access_token, transport: c.transport, iceServers: c.ice_servers });
    } catch { fail(); }
  }

  const live = state === "live";
  return (
    <main className="mx-auto max-w-2xl px-5 py-12">
      <h1 className="font-display text-4xl">Lotus Stays</h1>
      <p className="mt-2">Our AI receptionist can quote prices and take your reservation request.</p>
      <div className="my-10 flex flex-col items-center gap-3">
        <button disabled={state === "connecting"} onClick={live ? () => client.current.stopCall() : start}
          className={`size-44 rounded-full font-display text-xl focus-visible:outline-4 ${live ? "bg-lagoon text-white ring-8 ring-marigold" : "bg-marigold"}`}>
          {live ? "End call" : state === "connecting" ? "Connecting…" : "Start voice call"}
        </button>
        <p role="status">{error || (live ? "Listening. Speak naturally." : "Your microphone is used only during the call.")}</p>
      </div>
      <h2 className="font-display text-2xl">Rooms</h2>
      <select aria-label="Place" value={place} onChange={e => setPlace(e.target.value)} className="my-3 rounded border bg-white px-3 py-2">
        {[...new Set(rooms.map(r => r.place))].map(p => <option key={p}>{p}</option>)}
      </select>
      {rooms.filter(r => r.place === place).map(r => (
        <div key={r.id} className="flex justify-between gap-4 border-b border-lagoon/20 py-3">
          <span>{r.hotel}, {r.room_type}, up to {r.max_guests} guests</span>
          <span className="whitespace-nowrap">₹{r.price.toLocaleString("en-IN")} per night</span>
        </div>
      ))}
      <h2 className="mt-10 font-display text-2xl">My requests</h2>
      {requests.map(r => (
        <div key={r.id} className="flex justify-between gap-4 border-b border-lagoon/20 py-3">
          <span>{r.room_type}, {r.check_in} to {r.check_out}, ₹{r.quoted_price.toLocaleString("en-IN")}</span>
          <span className="capitalize">{r.status}</span>
        </div>
      ))}
      {!requests.length && <p className="py-3">No requests yet. Start a call to make one.</p>}
    </main>
  );
}
