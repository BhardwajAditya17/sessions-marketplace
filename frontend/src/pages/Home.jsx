import { useEffect, useState } from "react";
import { useAuth } from "../auth.jsx";
import { Link } from "../router.jsx";
import { formatDate, formatPrice, ListFooter, usePaged } from "../ui.jsx";

function SessionCard({ session }) {
  return (
    <Link to={`/sessions/${session.id}`} className="card session">
      <div className="cover">
        {session.image_url ? <img src={session.image_url} alt="" /> : <span aria-hidden="true">{session.title[0]}</span>}
      </div>
      <div className="body">
        <p className="muted small">{formatDate(session.starts_at)} · {session.duration_minutes} min</p>
        <h3>{session.title}</h3>
        <p className="muted small">with {session.creator.name}</p>
        <p className="row">
          <strong>{formatPrice(session.price)}</strong>
          <span className="muted small">{session.seats_left ? `${session.seats_left} seats left` : "Fully booked"}</span>
        </p>
      </div>
    </Link>
  );
}

export default function Home() {
  const { user } = useAuth();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [price, setPrice] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const list = usePaged(`/sessions/?${new URLSearchParams({ q: query, price })}`);

  return (
    <>
      <section className="hero">
        <h1>Find a session that helps you slow down</h1>
        <p>Meditation, yoga, breathwork and more, led by independent hosts.</p>
        {!user && <Link to="/login" className="button">Sign in to book</Link>}
      </section>
      <div className="filters">
        <input type="search" placeholder="Search sessions" aria-label="Search sessions"
          value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Price" value={price} onChange={(e) => setPrice(e.target.value)}>
          <option value="">Any price</option>
          <option value="free">Free</option>
          <option value="paid">Paid</option>
        </select>
      </div>
      <div className="grid">
        {list.items.map((session) => <SessionCard key={session.id} session={session} />)}
      </div>
      <ListFooter list={list} empty="No upcoming sessions match." />
    </>
  );
}
