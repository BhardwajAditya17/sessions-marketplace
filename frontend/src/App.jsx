import { useEffect, useState } from "react";
import { useAuth } from "./auth.jsx";
import { Link, navigate, usePath } from "./router.jsx";
import { Alert, Avatar, Spinner } from "./ui.jsx";
import Home from "./pages/Home.jsx";
import SessionDetail from "./pages/SessionDetail.jsx";
import Login from "./pages/Login.jsx";
import AuthCallback from "./pages/AuthCallback.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Creator from "./pages/Creator.jsx";
import SessionForm from "./pages/SessionForm.jsx";

function Protected({ children }) {
  const { user } = useAuth();
  useEffect(() => {
    if (!user) navigate(`/login?next=${encodeURIComponent(window.location.pathname)}`, { replace: true });
  }, [user]);
  return user ? children : null;
}

function route(path) {
  let match;
  if (path === "/") return <Home />;
  if (path === "/login") return <Login />;
  if ((match = path.match(/^\/auth\/callback\/(google|github)$/))) return <AuthCallback provider={match[1]} />;
  if ((match = path.match(/^\/sessions\/(\d+)$/))) return <SessionDetail key={match[1]} id={match[1]} />;
  if (path === "/dashboard") return <Protected><Dashboard /></Protected>;
  if (path === "/creator") return <Protected><Creator /></Protected>;
  if (path === "/creator/new") return <Protected><SessionForm key="new" /></Protected>;
  if ((match = path.match(/^\/creator\/edit\/(\d+)$/))) return <Protected><SessionForm key={match[1]} id={match[1]} /></Protected>;
  return (
    <div className="empty">
      <h1>Page not found</h1>
      <Link to="/">Back to all sessions</Link>
    </div>
  );
}

export default function App() {
  const { user, ready, signOut } = useAuth();
  const path = usePath();
  const [error, setError] = useState("");

  const logout = async () => {
    try {
      await signOut();
      navigate("/");
    } catch (e) {
      setError(e.message);
    }
  };

  const nav = (to, label) => (
    <Link to={to} aria-current={path === to ? "page" : undefined}>{label}</Link>
  );

  return (
    <>
      <header>
        <div className="container bar">
          <Link to="/" className="brand">Sessions</Link>
          <nav>
            {nav("/", "Explore")}
            {user ? (
              <>
                {nav("/dashboard", "My bookings")}
                {nav("/creator", user.role === "creator" ? "Creator" : "Host")}
                <Avatar person={user} />
                <button className="link" onClick={logout}>Sign out</button>
              </>
            ) : (
              ready && <Link to="/login" className="button">Sign in</Link>
            )}
          </nav>
        </div>
      </header>
      <main className="container">
        <Alert>{error}</Alert>
        {ready ? route(path) : <Spinner />}
      </main>
    </>
  );
}
