import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { setUnauthorizedHandler, tokenStore } from "../api/client";
import { Auth } from "../api/services";

const AuthContext = createContext(null);
export const STAFF_ROLES = ["EMPLOYEE", "COMPLIANCE_OFFICER", "ADMIN"];

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionMessage, setSessionMessage] = useState(null);

  const clear = useCallback((reason) => {
    tokenStore.clear();
    setUser(null);
    if (reason) setSessionMessage(reason);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler((code) => clear(code === "TOKEN_EXPIRED" ? "Your session expired. Please sign in again." : "Please sign in to continue."));
    if (!tokenStore.get()) { setLoading(false); return; }
    Auth.me().then(setUser).catch(() => clear()).finally(() => setLoading(false));
  }, [clear]);

  const login = useCallback(async (email, password) => {
    const res = await Auth.login({ email, password });
    tokenStore.set(res.access_token);
    setUser(res.user);
    setSessionMessage(null);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    try { await Auth.logout(); } catch { /* token may already be invalid */ }
    clear();
  }, [clear]);

  const value = useMemo(() => ({
    user, loading, login, logout, sessionMessage,
    isStaff: !!user && STAFF_ROLES.includes(user.role),
    isCompliance: !!user && ["COMPLIANCE_OFFICER", "ADMIN"].includes(user.role),
    isAdmin: user?.role === "ADMIN",
  }), [user, loading, login, logout, sessionMessage]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
export const homeFor = (user) => (!user ? "/login" : STAFF_ROLES.includes(user.role) ? "/compliance" : "/app");
