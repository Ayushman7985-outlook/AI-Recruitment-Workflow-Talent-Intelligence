import axios from "axios";
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const api = axios.create({ baseURL: API_URL + "/api" });
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("jat_token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
export function saveSession(token: string, user: unknown) {
  localStorage.setItem("jat_token", token); localStorage.setItem("jat_user", JSON.stringify(user));
}
export function clearSession() { localStorage.removeItem("jat_token"); localStorage.removeItem("jat_user"); }
