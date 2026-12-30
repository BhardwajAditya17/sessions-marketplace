import { useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { Link, navigate } from "../router.jsx";
import { Alert, Spinner } from "../ui.jsx";

const EMPTY = {
  title: "", description: "", starts_at: "", duration_minutes: 60,
  capacity: 10, price: 0, location: "Online", join_info: "",
};

/** ISO timestamp → value for <input type="datetime-local"> in local time. */
const toLocalInput = (iso) => {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

export default function SessionForm({ id }) {
  const { user } = useAuth();
  const [values, setValues] = useState(id ? null : EMPTY);
  const [original, setOriginal] = useState("");
  const [image, setImage] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!id) return;
    api(`/sessions/${id}/`).then((session) => {
      if (session.creator.id !== user.id) return setError("You can only edit your own sessions.");
      const local = toLocalInput(session.starts_at);
      setOriginal(local);
      setValues({ ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, session[k]])), starts_at: local });
    }, (e) => setError(e.message));
  }, [id, user.id]);

  if (user.role !== "creator") return <p className="empty"><Link to="/creator">Become a creator</Link> to publish sessions.</p>;
  if (!values) return error ? <Alert>{error}</Alert> : <Spinner />;

  const field = (name) => ({
    name, value: values[name], required: name !== "join_info",
    onChange: (e) => setValues({ ...values, [name]: e.target.value }),
  });

  const save = async (event) => {
    event.preventDefault();
    const body = new FormData();
    for (const [key, value] of Object.entries(values)) {
      if (key === "starts_at") {
        // Send only when changed, so seconds are not lost on edit.
        if (value !== original) body.append(key, new Date(value).toISOString());
      } else {
        body.append(key, value);
      }
    }
    if (image) body.append("image", image);
    setBusy(true);
    setError("");
    try {
      await api(id ? `/sessions/${id}/` : "/sessions/", { method: id ? "PATCH" : "POST", body });
      navigate("/creator");
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  };

  return (
    <form className="card panel form" onSubmit={save}>
      <h1>{id ? "Edit session" : "New session"}</h1>
      <label>Title<input {...field("title")} maxLength={140} /></label>
      <label>Description<textarea rows={5} {...field("description")} maxLength={5000} /></label>
      <div className="columns">
        <label>Starts at<input type="datetime-local" {...field("starts_at")} /></label>
        <label>Duration (minutes)<input type="number" min="5" max="1440" {...field("duration_minutes")} /></label>
        <label>Capacity<input type="number" min="1" max="10000" {...field("capacity")} /></label>
        <label>Price in ₹ (0 = free)<input type="number" min="0" max="999999" step="0.01" {...field("price")} /></label>
      </div>
      <label>Location<input {...field("location")} maxLength={200} /></label>
      <label>How to join (only attendees see this)<input {...field("join_info")} maxLength={500} /></label>
      <label>Cover image (max 5 MB)<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setImage(e.target.files[0])} /></label>
      <Alert>{error}</Alert>
      <div className="actions">
        <button disabled={busy}>{busy ? "Saving…" : id ? "Save changes" : "Publish session"}</button>
        <Link to="/creator" className="button secondary">Back</Link>
      </div>
    </form>
  );
}
