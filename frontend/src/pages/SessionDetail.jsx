import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { pay } from "../checkout.js";
import { Link, navigate } from "../router.jsx";
import { Alert, Avatar, ErrorState, formatDate, formatPrice, Spinner } from "../ui.jsx";

export default function SessionDetail({ id }) {
  const { user } = useAuth();
  const [session, setSession] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoadError("");
    try {
      setSession(await api(`/sessions/${id}/`));
    } catch (e) {
      setLoadError(e.status === 404 ? "This session does not exist." : e.message);
    }
  }, [id]);

  useEffect(() => { load(); }, [load, user?.id]);

  const book = async () => {
    if (!user) return navigate(`/login?next=/sessions/${id}`);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const { booking, checkout } = await api(`/sessions/${id}/book/`, { method: "POST" });
      const result = checkout ? await pay(booking.id, checkout, user) : booking;
      if (result.status === "confirmed") {
        setNotice(
          result.payment_status === "offline"
            ? "Booked. Online payment is off on this server, so please pay the host directly."
            : "You're booked."
        );
      } else {
        setError("The seat was no longer available. Your payment is being refunded.");
      }
    } catch (e) {
      setError(e.message);
    }
    await load();
    setBusy(false);
  };

  if (loadError) return <ErrorState message={loadError} retry={load} />;
  if (!session) return <Spinner />;

  const started = new Date(session.starts_at) <= new Date();
  const booking = session.my_booking;

  let action;
  if (session.is_cancelled) action = <p>This session was cancelled.</p>;
  else if (user?.id === session.creator.id) action = <Link to={`/creator/edit/${id}`} className="button">Edit your session</Link>;
  else if (booking?.status === "confirmed") action = <p>You have a seat. <Link to="/dashboard">View my bookings</Link></p>;
  else if (started) action = <p>This session has already started.</p>;
  else if (!booking && !session.seats_left) action = <button disabled>Fully booked</button>;
  else action = (
    <button onClick={book} disabled={busy}>
      {busy ? "Please wait…" : booking ? "Complete payment" : "Book Now"}
    </button>
  );

  return (
    <article className="detail">
      <div>
        {session.image_url && <img className="banner" src={session.image_url} alt="" />}
        <h1>{session.title}</h1>
        <p className="person"><Avatar person={session.creator} /> Hosted by {session.creator.name}</p>
        <p className="description">{session.description}</p>
      </div>
      <aside className="card panel">
        <p className="price">{formatPrice(session.price)}</p>
        <dl>
          <dt>When</dt><dd>{formatDate(session.starts_at)}</dd>
          <dt>Duration</dt><dd>{session.duration_minutes} minutes</dd>
          <dt>Where</dt><dd>{session.location}</dd>
          <dt>Seats left</dt><dd>{session.seats_left} of {session.capacity}</dd>
          {session.join_info && <><dt>How to join</dt><dd>{session.join_info}</dd></>}
        </dl>
        <Alert>{error}</Alert>
        <Alert kind="success">{notice}</Alert>
        {action}
      </aside>
    </article>
  );
}
