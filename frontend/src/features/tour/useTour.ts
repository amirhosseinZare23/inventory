import { useCallback, useState } from "react";

const STORAGE_KEY = "tour.completed";

function isCompleted() {
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    // Storage can be unavailable (private mode); then the tour is simply not shown automatically.
    return true;
  }
}

function markCompleted() {
  try {
    localStorage.setItem(STORAGE_KEY, "1");
  } catch {
    // Ignore: at worst the tour starts again next time.
  }
}

/**
 * Open/close state of the tour. It opens by itself the first time `ready` becomes true (the
 * user is on the dashboard of an organization); once finished or skipped it opens only when
 * the user asks for it.
 */
export function useTour({ ready }: { ready: boolean }) {
  const [completed, setCompleted] = useState(isCompleted);
  const [requested, setRequested] = useState(false);

  const start = useCallback(() => setRequested(true), []);
  const close = useCallback(() => {
    markCompleted();
    setCompleted(true);
    setRequested(false);
  }, []);

  return { open: requested || (ready && !completed), start, close };
}
