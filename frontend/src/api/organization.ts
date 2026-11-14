/** The organization sent as X-Organization-ID with every API request. */

const STORAGE_KEY = "organization_id";

let currentOrganizationId: number | null = readStored();

function readStored(): number | null {
  try {
    const value = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isInteger(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

export function getOrganizationId() {
  return currentOrganizationId;
}

export function getStoredOrganizationId() {
  return readStored();
}

export function setOrganizationId(id: number | null) {
  currentOrganizationId = id;
  try {
    if (id === null) localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, String(id));
  } catch {
    // Without storage the choice lasts only for this page.
  }
}
