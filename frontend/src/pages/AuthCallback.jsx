import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { Link, navigate } from "../router.jsx";
import { Alert, Spinner } from "../ui.jsx";
import { safeNext } from "./Login.jsx";

export default function AuthCallback({ provider }) {
  const { signIn } = useAuth();
  const [error, setError] = useState("");
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // an authorization code works only once
    started.current = true;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    if (!code) {
      setError("Sign-in was cancelled.");
      return;
    }
    api(`/auth/${provider}/callback/`, { method: "POST", body: { code, state: params.get("state") } })
      .then((data) => {
        signIn(data);
        let next = "/";
        try { next = safeNext(sessionStorage.getItem("next")); } catch { /* storage blocked */ }
        navigate(next, { replace: true });
      })
      .catch((e) => setError(e.message));
  }, [provider, signIn]);

  if (!error) return <Spinner />;
  return (
    <div className="empty">
      <Alert>{error}</Alert>
      <Link to="/login">Try signing in again</Link>
    </div>
  );
}
