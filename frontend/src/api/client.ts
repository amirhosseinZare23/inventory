import axios from "axios";

/** The single HTTP client of the app. Nginx serves the API on the same origin. */
export const api = axios.create({
  baseURL: "/api/v1",
  headers: { "Content-Type": "application/json" },
});

/** Client for endpoints outside /api/v1 (health). */
export const rootApi = axios.create({ baseURL: "/api" });
