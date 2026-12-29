import axios from "axios";

const TOKEN_KEY = "sb_token";

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "/api", timeout: 120000 });

api.interceptors.request.use((config) => {
  const t = tokenStore.get();
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

api.interceptors.response.use(
  (r) => r,
  (error) => {
    const status = error.response?.status;
    const code = error.response?.data?.error?.code;
    if (status === 401 && !error.config?.url?.includes("/auth/login")) {
      onUnauthorized(code);
    }
    return Promise.reject(error);
  },
);

/** Normalises any API error into { status, code, message, details }. */
export function apiError(err) {
  const e = err?.response?.data?.error;
  if (e) return { status: err.response.status, code: e.code, message: e.message, details: e.details };
  if (err?.code === "ECONNABORTED") return { status: 0, code: "TIMEOUT", message: "The request timed out. Please try again." };
  if (!err?.response) return { status: 0, code: "NETWORK", message: "Cannot reach the CBA platform API. Check that the backend is running." };
  return { status: err.response.status, code: "HTTP", message: `Request failed (${err.response.status}).` };
}

export async function download(url, params, fallbackName) {
  const res = await api.get(url, { params, responseType: "blob" });
  const cd = res.headers["content-disposition"] || "";
  const name = /filename="?([^"]+)"?/.exec(cd)?.[1] || fallbackName;
  const href = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}

export default api;
