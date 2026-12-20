import axios from "axios";

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL });

// 1) Before every request: attach the login token (if we have one)
api.interceptors.request.use((config) => {
    const token = localStorage.getItem("token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
});

// 2) After every response: if the server says 401 (token expired/invalid), log out
api.interceptors.response.use(
    (res) => res,
    (err) => {
        if (err.response?.status === 401 && window.location.pathname !== "/login" && !err.config?.url?.startsWith("/auth/")) {
            localStorage.removeItem("token");
            localStorage.removeItem("user");
            window.location.href = "/login";
        }
        return Promise.reject(err);
    }
);

// Turn any server error into one readable sentence
export function errorText(err) {
    const d = err.response?.data?.detail;
    if (typeof d === "string") return d;
    if (d && typeof d === "object" && d.message) return d.message;
    if (Array.isArray(d)) return d.map((x) => x.msg).join(", ");
    if (!err.response) return "Cannot reach the server. Is the backend running?";
    return "Something went wrong. Please try again.";
}

export default api;