import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";

export const formatDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

export const formatPrice = (value) =>
  Number(value) === 0
    ? "Free"
    : new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(value);

export const Spinner = () => <p className="muted" role="status">Loading…</p>;

export const Alert = ({ children, kind = "error" }) =>
  children ? <p className={`alert ${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</p> : null;

export function ErrorState({ message, retry }) {
  return (
    <div className="empty">
      <Alert>{message}</Alert>
      {retry && <button className="secondary" onClick={retry}>Try again</button>}
    </div>
  );
}

export function Avatar({ person, size = 32 }) {
  const style = { width: size, height: size, fontSize: size / 2.3 };
  return person.avatar_url ? (
    <img className="avatar" style={style} src={person.avatar_url} alt="" referrerPolicy="no-referrer" />
  ) : (
    <span className="avatar" style={style} aria-hidden="true">{(person.name || "?")[0].toUpperCase()}</span>
  );
}

/** Load a paginated endpoint. `more` appends the next page. */
export function usePaged(path) {
  const [state, setState] = useState({ items: [], next: null, loading: true, error: "" });
  const latest = useRef(0);

  const load = useCallback(async (url, append) => {
    const id = ++latest.current;
    setState((s) => ({ ...s, items: append ? s.items : [], loading: true, error: "" }));
    try {
      const data = await api(url);
      if (id !== latest.current) return; // a newer request replaced this one
      const next = data.next ? new URL(data.next).search : null;
      setState((s) => ({
        items: append ? [...s.items, ...data.results] : data.results,
        next, loading: false, error: "",
      }));
    } catch (error) {
      if (id === latest.current) setState((s) => ({ ...s, loading: false, error: error.message }));
    }
  }, []);

  const reload = useCallback(() => load(path, false), [load, path]);
  useEffect(() => { reload(); }, [reload]);

  const more = () => load(path.split("?")[0] + state.next, true);
  return { ...state, reload, more };
}

export function ListFooter({ list, empty }) {
  if (list.error) return <ErrorState message={list.error} retry={list.reload} />;
  if (list.loading) return <Spinner />;
  if (!list.items.length) return <div className="empty">{empty}</div>;
  return list.next ? <p className="center"><button className="secondary" onClick={list.more}>Load more</button></p> : null;
}
