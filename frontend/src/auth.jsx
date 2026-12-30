import { createContext, useContext, useEffect, useState } from "react";
import { api, refresh, setAccessToken, setSignedOutHandler } from "./api.js";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setSignedOutHandler(() => setUser(null));
    // The OAuth callback page signs in by itself.
    if (window.location.pathname.startsWith("/auth/callback/")) {
      setReady(true);
      return;
    }
    (async () => {
      try {
        if (await refresh()) setUser(await api("/me/"));
      } catch {
        // Offline or server down: continue signed out; pages show their own errors.
      }
      setReady(true);
    })();
  }, []);

  const signIn = ({ access, user: profile }) => {
    setAccessToken(access);
    setUser(profile);
  };

  const signOut = async () => {
    await api("/auth/logout/", { method: "POST" });
    setAccessToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, setUser, ready, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}
