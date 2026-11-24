#!/usr/bin/env node
// Takes the screenshots used in the user manual, in Persian and English, from a running
// stack with the grocery sample data (seed_grocery). Needs Node 22 and Google Chrome.
//
//   node scripts/capture-screenshots.mjs                      # all shots, both languages
//   node scripts/capture-screenshots.mjs --only tour-welcome  # one shot
//   BASE_URL=http://localhost:8090 node scripts/capture-screenshots.mjs
//
// Chrome is driven through the DevTools protocol, so no npm package is needed. The script
// logs in through the API, puts the session into the page's localStorage exactly as the
// login form would, and switches the user's preferred language for the English shots
// (it is set back to Persian at the end).
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:8080";
const CHROME = process.env.CHROME ?? "google-chrome";
const PASSWORD = process.env.GROCERY_PASSWORD ?? "Grocery-Pass-2026";
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "docs", "user-manual", "images");
const WIDTH = 1366;
const HEIGHT = 820;

// path: the page; ref: a document to open, looked up by its number; tour: open the tour and
// press Next that many times; click: CSS selector of a button to press before the shot.
const SHOTS = [
  { name: "login", user: null, path: "/login" },
  { name: "dashboard", user: "manager", path: "/" },
  { name: "tour-welcome", user: "owner", path: "/", tour: 0 },
  { name: "tour-language", user: "owner", path: "/", tour: 2 },
  { name: "tour-purchases", user: "owner", path: "/", tour: 8 },
  { name: "inventory", user: "manager", path: "/inventory" },
  { name: "low-stock", user: "manager", path: "/inventory/low-stock" },
  { name: "products", user: "manager", path: "/products" },
  { name: "purchases", user: "manager", path: "/purchases" },
  { name: "purchase-detail", user: "operator", ref: ["purchases", "PO-000002"] },
  { name: "sales-detail", user: "manager", ref: ["sales", "SO-000004"] },
  { name: "transfer-detail", user: "operator", ref: ["transfers", "TR-000003"] },
  { name: "reports", user: "manager", path: "/reports" },
  { name: "audit", user: "owner", path: "/audit" },
  { name: "members", user: "owner", path: "/members" },
];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Logins and token refreshes share a rate limit (THROTTLE_AUTH, 10 per minute by default).
// Every page load with a session refreshes the token once, so pace the requests.
const AUTH_PER_MINUTE = Number(process.env.AUTH_PER_MINUTE ?? 8);
const authCalls = [];
async function authSlot() {
  for (;;) {
    const now = Date.now();
    while (authCalls.length && now - authCalls[0] > 61_000) authCalls.shift();
    if (authCalls.length < AUTH_PER_MINUTE) break;
    await sleep(61_000 - (now - authCalls[0]));
  }
  authCalls.push(Date.now());
}

// --- API -----------------------------------------------------------------------------

async function apiCall(method, path, { token, organization, body } = {}) {
  const response = await fetch(`${BASE_URL}/api/v1/${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
      ...(organization && { "X-Organization-ID": String(organization) }),
    },
    body: body && JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`${method} ${path}: HTTP ${response.status}`);
  return response.status === 204 ? null : response.json();
}

const sessions = new Map();
async function session(role) {
  if (!sessions.has(role)) {
    const email = `${role}@sabzineh.example`;
    await authSlot();
    const tokens = await apiCall("POST", "auth/token/", { body: { email, password: PASSWORD } });
    const me = await apiCall("GET", "users/me/", { token: tokens.access });
    const organization = me.memberships.find((m) => m.organization.name.includes("سبزینه"));
    if (!organization) throw new Error(`${email} is not in the grocery organization`);
    sessions.set(role, { ...tokens, organization: organization.organization.id });
  }
  return sessions.get(role);
}

async function setLanguage(role, language) {
  const s = await session(role);
  await apiCall("PATCH", "users/me/", { token: s.access, body: { preferred_language: language } });
}

async function documentPath(user, [resource, number]) {
  const s = await session(user);
  const page = await apiCall("GET", `${resource}/?search=${number}`, {
    token: s.access,
    organization: s.organization,
  });
  const found = page.results.find((row) => row.number === number);
  if (!found) throw new Error(`${number} not found; is the grocery sample data loaded?`);
  return `/${resource}/${found.id}`;
}

// --- Chrome --------------------------------------------------------------------------

async function startChrome() {
  const profile = mkdtempSync(join(tmpdir(), "manual-chrome-"));
  const port = 9300 + Math.floor(Math.random() * 500);
  const chrome = spawn(
    CHROME,
    [
      "--headless=new",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profile}`,
      "--no-first-run",
      "--hide-scrollbars",
      "--force-device-scale-factor=1",
      `--window-size=${WIDTH},${HEIGHT}`,
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  let targets;
  for (let i = 0; i < 50 && !targets; i++) {
    await sleep(200);
    targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json(), () => null);
  }
  const page = targets?.find((t) => t.type === "page");
  if (!page) throw new Error("Chrome did not start");

  const socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = reject;
  });
  let nextId = 1;
  const pending = new Map();
  const listeners = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    } else if (message.method) {
      listeners.get(message.method)?.splice(0).forEach((fn) => fn(message.params));
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = nextId++;
      pending.set(id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  const once = (event) =>
    new Promise((resolve) => listeners.set(event, [...(listeners.get(event) ?? []), resolve]));
  const close = async () => {
    socket.close();
    const exited = new Promise((resolve) => chrome.once("exit", resolve));
    chrome.kill();
    await exited;
    rmSync(profile, { recursive: true, force: true });
  };
  return { send, once, close };
}

async function evaluate(chrome, expression) {
  const { result, exceptionDetails } = await chrome.send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? expression);
  return result.value;
}

async function open(chrome, path) {
  const loaded = chrome.once("Page.loadEventFired");
  await chrome.send("Page.navigate", { url: `${BASE_URL}${path}` });
  await loaded;
}

/** Waits until requests are answered and nothing says "Loading..." any more. */
async function settle(chrome) {
  for (let i = 0; i < 40; i++) {
    await sleep(250);
    const busy = await evaluate(
      chrome,
      `[...document.querySelectorAll("body *")].some(e => e.children.length === 0 && /^(Loading\\.\\.\\.|در حال بارگذاری)/.test(e.textContent.trim()))`,
    );
    if (!busy && i >= 3) break;
  }
  await sleep(400);
}

async function waitFor(chrome, condition, timeout = 5000) {
  for (let waited = 0; waited < timeout; waited += 200) {
    if (await evaluate(chrome, condition)) return true;
    await sleep(200);
  }
  return false;
}

async function capture(chrome, shot, language) {
  // Start every shot from an empty browser state on the app's own origin. Clear storage
  // before loading a page, or the app would use (and rotate) the previous shot's session.
  await chrome.send("Storage.clearDataForOrigin", {
    origin: new URL(BASE_URL).origin,
    storageTypes: "local_storage",
  });
  await open(chrome, "/login");
  const storage = { language, "tour.completed": shot.tour === undefined ? "1" : "" };
  if (shot.user) {
    const s = await session(shot.user);
    Object.assign(storage, { refresh_token: s.refresh, organization_id: String(s.organization) });
  }
  await evaluate(
    chrome,
    `localStorage.clear(); for (const [k, v] of Object.entries(${JSON.stringify(storage)})) if (v) localStorage.setItem(k, v);`,
  );

  const path = shot.ref ? await documentPath(shot.user, shot.ref) : shot.path;
  if (shot.user) await authSlot(); // the page refreshes the token when it loads
  await open(chrome, path);
  await settle(chrome);

  if (shot.tour !== undefined) {
    const shown = await waitFor(chrome, `!!document.querySelector('[role=dialog]')`);
    if (!shown) throw new Error(`The tour did not open on ${await evaluate(chrome, "location.href")}`);
    for (let i = 0; i < shot.tour; i++) {
      // The last button of the tour card is "Next".
      await evaluate(chrome, `document.querySelector('[role=dialog] .mt-4 button:last-child').click()`);
      await sleep(350);
    }
    await sleep(300);
  }

  const { data } = await chrome.send("Page.captureScreenshot", { format: "png" });
  if (shot.user) {
    // The page rotated the refresh token (the old one is now invalid); keep the new one for
    // the next shot, so each user logs in only once (logins are rate limited).
    const refresh = await evaluate(chrome, `localStorage.getItem("refresh_token")`);
    if (refresh) (await session(shot.user)).refresh = refresh;
  }
  const file = join(OUT, language, `${shot.name}.png`);
  writeFileSync(file, Buffer.from(data, "base64"));
  console.log(`  ${language}/${shot.name}.png`);
}

// --- Main ----------------------------------------------------------------------------

const only = process.argv.includes("--only") ? process.argv[process.argv.indexOf("--only") + 1] : null;
const shots = SHOTS.filter((s) => !only || s.name === only);
const users = [...new Set(shots.map((s) => s.user).filter(Boolean))];

const chrome = await startChrome();
try {
  await chrome.send("Page.enable");
  await chrome.send("Emulation.setDeviceMetricsOverride", {
    width: WIDTH,
    height: HEIGHT,
    deviceScaleFactor: 1,
    mobile: false,
  });
  for (const language of ["fa", "en"]) {
    mkdirSync(join(OUT, language), { recursive: true });
    for (const user of users) await setLanguage(user, language);
    for (const shot of shots) await capture(chrome, shot, language);
  }
} finally {
  for (const user of users) await setLanguage(user, "fa").catch(() => undefined);
  await chrome.close();
}
