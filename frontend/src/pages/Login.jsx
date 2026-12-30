import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { navigate } from "../router.jsx";
import { Alert, ErrorState, Spinner } from "../ui.jsx";

const LABELS = { google: "Google", github: "GitHub" };

/** Only same-site paths are allowed as a post-login destination. */
export const safeNext = (next) => (next && /^\/(?![/\\])/.test(next) ? next : "/");

export default function Login() {
  const { user } = useAuth();
  const [providers, setProviders] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const next = safeNext(new URLSearchParams(window.location.search).get("next"));

  const load = useCallback(() => {
    setLoadError("");
    api("/auth/providers/").then((d) => setProviders(d.providers), (e) => setLoadError(e.message));
  }, []);
  useEffect(load, [load]);
  useEffect(() => { if (user) navigate(next, { replace: true }); }, [user, next]);

  const start = async (provider) => {
    setError("");
    try {
      const { url } = await api(`/auth/${provider}/url/`);
      try { sessionStorage.setItem("next", next); } catch { /* storage blocked */ }
      window.location.assign(url);
    } catch (e) {
      setError(e.message);
    }
  };

  if (loadError) return <ErrorState message={loadError} retry={load} />;
  if (!providers) return <Spinner />;

  return (
    <div className="card panel narrow center">
      <h1>Sign in</h1>
      <p className="muted">Book sessions, or host your own.</p>
      <Alert>{error}</Alert>
      {providers.map((p) => (
        <button key={p} onClick={() => start(p)}>Continue with {LABELS[p]}</button>
      ))}
      {!providers.length && (
        <Alert>No sign-in method is configured. Add Google or GitHub OAuth keys to .env (see the README).</Alert>
      )}
    </div>
  );
}
