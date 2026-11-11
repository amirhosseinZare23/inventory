/**
 * Token storage.
 * - The access token lives only in memory, so it disappears when the tab closes.
 * - The refresh token is kept in localStorage so a reload keeps the session.
 *   An HTTP-only cookie would be safer against XSS; see docs/04-frontend-guide.md.
 */

const REFRESH_KEY = "refresh_token";

let accessToken: string | null = null;

export function getAccessToken() {
  return accessToken;
}

export function getRefreshToken(): string | null {
  try {
    return localStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

export function setTokens(tokens: { access: string; refresh?: string }) {
  accessToken = tokens.access;
  if (tokens.refresh) {
    try {
      localStorage.setItem(REFRESH_KEY, tokens.refresh);
    } catch {
      // Without storage the session simply ends on reload.
    }
  }
}

export function clearTokens() {
  accessToken = null;
  try {
    localStorage.removeItem(REFRESH_KEY);
  } catch {
    // Nothing to clear.
  }
}
