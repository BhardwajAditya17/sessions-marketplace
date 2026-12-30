import { useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { pay } from "../checkout.js";
import { Link } from "../router.jsx";
import { Alert, Avatar, formatDate, formatPrice, ListFooter, usePaged } from "../ui.jsx";

const PAYMENT = {
  offline: "Pay the host", pending: "Payment pending", paid: "Paid",
  refund_pending: "Refund pending", refunded: "Refunded",
};

function Bookings() {
  const { user } = useAuth();
  const [scope, setScope] = useState("active");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);
  const list = usePaged(`/bookings/?scope=${scope}`);

  const run = async (id, task) => {
    setBusy(id);
    setError("");
    try {
      await task();
    } catch (e) {
      setError(e.message);
    }
    setBusy(null);
    list.reload();
  };

  const cancel = (booking) => {
    if (!window.confirm(`Cancel your booking for "${booking.session.title}"?`)) return;
    run(booking.id, () => api(`/bookings/${booking.id}/cancel/`, { method: "POST" }));
  };

  const resume = (booking) =>
    run(booking.id, async () => {
      const { booking: current, checkout } = await api(`/sessions/${booking.session.id}/book/`, { method: "POST" });
      if (checkout) await pay(current.id, checkout, user);
    });

  return (
    <section>
      <div className="tabs">
        {["active", "past"].map((s) => (
          <button key={s} aria-pressed={scope === s} onClick={() => setScope(s)}>
            {s === "active" ? "Active" : "Past"}
          </button>
        ))}
      </div>
      <Alert>{error}</Alert>
      {list.items.map((b) => (
        <div key={b.id} className="card item">
          <div>
            <h3><Link to={`/sessions/${b.session.id}`}>{b.session.title}</Link></h3>
            <p className="muted small">{formatDate(b.session.starts_at)} · {b.session.location} · {formatPrice(b.amount)}</p>
            {b.session.join_info && <p className="small">Join: {b.session.join_info}</p>}
            <p>
              <span className={`badge ${b.status}`}>{b.session.is_cancelled ? "Session cancelled" : b.status}</span>
              {PAYMENT[b.payment_status] && <span className="badge">{PAYMENT[b.payment_status]}</span>}
            </p>
          </div>
          {scope === "active" && new Date(b.session.starts_at) > new Date() && (
            <div className="actions">
              {b.status === "pending" && <button disabled={busy === b.id} onClick={() => resume(b)}>Pay now</button>}
              <button className="secondary" disabled={busy === b.id} onClick={() => cancel(b)}>Cancel booking</button>
            </div>
          )}
        </div>
      ))}
      <ListFooter list={list} empty={scope === "active"
        ? <>No active bookings. <Link to="/">Explore sessions</Link></>
        : "Nothing here yet."} />
    </section>
  );
}

function Profile() {
  const { user, setUser } = useAuth();
  const [name, setName] = useState(user.name);
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData();
    body.append("name", name);
    if (file) body.append("avatar", file);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      setUser(await api("/me/", { method: "PATCH", body }));
      setFile(null);
      form.reset();
      setNotice("Profile saved.");
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  };

  return (
    <form className="card panel" onSubmit={save}>
      <h2>Profile</h2>
      <div className="person"><Avatar person={user} size={56} /><span className="muted small">{user.email || "No verified email"}</span></div>
      <label>Name<input value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} /></label>
      <label>New avatar (max 5 MB)<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setFile(e.target.files[0])} /></label>
      <Alert>{error}</Alert>
      <Alert kind="success">{notice}</Alert>
      <button disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
      <p className="muted small">Account type: {user.role}</p>
    </form>
  );
}

export default function Dashboard() {
  return (
    <>
      <h1>My dashboard</h1>
      <div className="split">
        <Bookings />
        <Profile />
      </div>
    </>
  );
}
