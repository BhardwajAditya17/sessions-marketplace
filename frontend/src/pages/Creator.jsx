import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { Link } from "../router.jsx";
import { Alert, formatDate, formatPrice, ListFooter, usePaged } from "../ui.jsx";

function BecomeCreator() {
  const { setUser } = useAuth();
  const [error, setError] = useState("");
  const upgrade = async () => {
    try {
      setUser(await api("/me/become-creator/", { method: "POST" }));
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <div className="card panel narrow center">
      <h1>Host your own sessions</h1>
      <p className="muted">Creator accounts can publish sessions and see who booked them. You can still book other hosts' sessions.</p>
      <Alert>{error}</Alert>
      <button onClick={upgrade}>Become a creator</button>
    </div>
  );
}

function CreatorDashboard() {
  const sessions = usePaged("/creator/sessions/");
  const [filter, setFilter] = useState("");
  const bookings = usePaged(`/creator/bookings/${filter ? `?session=${filter}` : ""}`);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  const loadStats = useCallback(() => {
    api("/creator/stats/").then(setStats, (e) => setError(e.message));
  }, []);
  useEffect(loadStats, [loadStats]);

  const act = async (question, path, method) => {
    if (!window.confirm(question)) return;
    setError("");
    try {
      await api(path, { method });
    } catch (e) {
      setError(e.message);
    }
    sessions.reload();
    bookings.reload();
    loadStats();
  };

  return (
    <>
      <div className="row">
        <h1>Creator dashboard</h1>
        <Link to="/creator/new" className="button">New session</Link>
      </div>
      {stats && (
        <div className="stats">
          {[["Sessions", stats.sessions], ["Upcoming", stats.upcoming], ["Confirmed bookings", stats.bookings], ["Online revenue", `₹${stats.revenue}`]].map(([label, value]) => (
            <div key={label} className="card panel"><span className="muted small">{label}</span><strong>{value}</strong></div>
          ))}
        </div>
      )}
      <Alert>{error}</Alert>

      <h2>My sessions</h2>
      {sessions.items.map((s) => {
        const upcoming = new Date(s.starts_at) > new Date() && !s.is_cancelled;
        return (
          <div key={s.id} className="card item">
            <div>
              <h3><Link to={`/sessions/${s.id}`}>{s.title}</Link></h3>
              <p className="muted small">{formatDate(s.starts_at)} · {formatPrice(s.price)} · {s.capacity - s.seats_left}/{s.capacity} booked</p>
              {s.is_cancelled && <span className="badge cancelled">cancelled</span>}
            </div>
            <div className="actions">
              <button className="secondary" onClick={() => setFilter(String(s.id))}>Bookings</button>
              {upcoming && <Link to={`/creator/edit/${s.id}`} className="button secondary">Edit</Link>}
              {upcoming && (
                <button className="secondary" onClick={() => act(`Cancel "${s.title}"? All bookings will be cancelled and payments refunded.`, `/sessions/${s.id}/cancel/`, "POST")}>Cancel</button>
              )}
              <button className="danger" onClick={() => act(`Delete "${s.title}"? This cannot be undone.`, `/sessions/${s.id}/`, "DELETE")}>Delete</button>
            </div>
          </div>
        );
      })}
      <ListFooter list={sessions} empty="You have not created any sessions yet." />

      <div className="row">
        <h2>Booking overview</h2>
        {filter && <button className="link" onClick={() => setFilter("")}>Show all sessions</button>}
      </div>
      {bookings.items.length > 0 && (
        <div className="card table">
          <table>
            <thead><tr><th>Attendee</th><th>Session</th><th>Status</th><th>Amount</th><th>Booked</th></tr></thead>
            <tbody>
              {bookings.items.map((b) => (
                <tr key={b.id}>
                  <td>{b.user.name}<br /><span className="muted small">{b.email}</span></td>
                  <td>{b.session.title}</td>
                  <td><span className={`badge ${b.status}`}>{b.status}</span></td>
                  <td>{formatPrice(b.amount)}</td>
                  <td>{formatDate(b.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ListFooter list={bookings} empty="No bookings yet." />
    </>
  );
}

export default function Creator() {
  const { user } = useAuth();
  return user.role === "creator" ? <CreatorDashboard /> : <BecomeCreator />;
}
