import { createContext, useContext, useEffect, useState } from "react";
import api from "../api";

const AuthContext = createContext(null);

function savedUser() {
    if (!localStorage.getItem("token")) { localStorage.removeItem("user"); return null; }   // no token = not logged in
    try { return JSON.parse(localStorage.getItem("user")); } catch { return null; }
}

export function AuthProvider({ children }) {
    const [user, setUser] = useState(savedUser);
    // "ready" = we finished checking the saved token with the server
    const [ready, setReady] = useState(!localStorage.getItem("token"));

    const store = (token, u) => {
        localStorage.setItem("token", token);
        localStorage.setItem("user", JSON.stringify(u));
        setUser(u);
    };
    const clear = () => {
        localStorage.removeItem("token");
        localStorage.removeItem("user");
        setUser(null);
    };

    // On every page load: if a token is saved, ask the server who we are.
    // (The server is the truth: role/permissions/disabled-account are re-checked.)
    useEffect(() => {
        if (!localStorage.getItem("token")) return;
        api.get("/auth/me")
            .then((res) => {
                localStorage.setItem("user", JSON.stringify(res.data));
                setUser(res.data);
            })
            .catch(clear)
            .finally(() => setReady(true));
    }, []);

    const login = async (email, password) => {
        const { data } = await api.post("/auth/login", { email, password });
        store(data.token, data.user);
        return data.user;
    };
    const register = (payload) => api.post("/auth/register", payload);
    const updateUser = (u) => {
    localStorage.setItem("user", JSON.stringify(u));
    setUser(u);
  };
  const can = (perm) => !!user && (user.permissions || []).includes(perm);

    return (
        <AuthContext.Provider value={{ user, ready, login, register, logout: clear, can, updateUser }}>
            {children}
        </AuthContext.Provider>
    );
}

export const useAuth = () => useContext(AuthContext);