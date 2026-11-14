#!/usr/bin/env node
// Fails when the Persian and English translation files do not have exactly the same keys.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const root = new URL("../src/locales/", import.meta.url).pathname;
const languages = ["fa", "en"];

function flatten(object, prefix = "") {
  return Object.entries(object).flatMap(([key, value]) =>
    value && typeof value === "object"
      ? flatten(value, `${prefix}${key}.`)
      : [`${prefix}${key}`],
  );
}

function load(language) {
  const result = {};
  for (const file of readdirSync(join(root, language))) {
    if (!file.endsWith(".json")) continue;
    const namespace = file.replace(/\.json$/, "");
    const data = JSON.parse(readFileSync(join(root, language, file), "utf8"));
    result[namespace] = new Set(flatten(data));
  }
  return result;
}

const [fa, en] = languages.map(load);
const problems = [];

for (const namespace of new Set([...Object.keys(fa), ...Object.keys(en)])) {
  if (!fa[namespace]) problems.push(`fa/${namespace}.json is missing`);
  if (!en[namespace]) problems.push(`en/${namespace}.json is missing`);
  if (!fa[namespace] || !en[namespace]) continue;
  for (const key of fa[namespace]) {
    if (!en[namespace].has(key)) problems.push(`en/${namespace}.json is missing "${key}"`);
  }
  for (const key of en[namespace]) {
    if (!fa[namespace].has(key)) problems.push(`fa/${namespace}.json is missing "${key}"`);
  }
}

// --- Keys used in the code ---------------------------------------------------------
// Finds literal keys in t("...") calls. A key without "ns:" is looked up in the namespaces
// the file passes to useTranslation(...), or "common" when it passes none. Keys built at
// runtime (t(`status.${value}`)) cannot be checked here; their prefix must exist instead.

const srcRoot = new URL("../src/", import.meta.url).pathname;

function sourceFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return entry.name === "locales" ? [] : sourceFiles(path);
    return /\.(ts|tsx)$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name) ? [path] : [];
  });
}

function hasKey(namespace, key) {
  const keys = fa[namespace];
  if (!keys) return false;
  if (key === "") return true; // fully dynamic, e.g. t(`errors:${code}`)
  // A dynamic key "status.${x}" is accepted when any key starts with "status.".
  if (key.endsWith(".")) return [...keys].some((k) => k.startsWith(key));
  return keys.has(key) || [...keys].some((k) => k.startsWith(`${key}_`)); // plural forms
}

const used = new Map(); // namespace -> Set of keys
for (const file of sourceFiles(srcRoot)) {
  const text = readFileSync(file, "utf8");
  // Every useTranslation(...) in the file counts; one without arguments means "common".
  const namespaces = new Set();
  for (const match of text.matchAll(/useTranslation\(\s*(\[[^\]]*\]|"[^"]*")?/g)) {
    if (!match[1]) namespaces.add("common");
    else for (const ns of match[1].matchAll(/"([^"]+)"/g)) namespaces.add(ns[1]);
  }
  if (namespaces.size === 0) namespaces.add("common");
  const calls = [
    ...text.matchAll(/\bt\(\s*"([^"]+)"/g),
    ...text.matchAll(/\bt\(\s*`([^`$]+)\$\{/g), // dynamic: keep the literal prefix
    ...text.matchAll(/label: "([a-z]+:[^"]+)"/g), // navigation labels
  ];
  for (const [, raw] of calls) {
    if (raw.includes(" ")) continue; // not a key (plain text inside a test helper)
    const [namespace, key] = raw.includes(":") ? raw.split(":", 2) : [null, raw];
    const candidates = namespace ? [namespace] : [...namespaces];
    if (!candidates.some((ns) => hasKey(ns, key))) {
      problems.push(`${file.replace(srcRoot, "src/")}: key "${raw}" is not in ${candidates.join("/")}`);
    }
    for (const ns of candidates) {
      if (!used.has(ns)) used.set(ns, new Set());
      used.get(ns).add(key);
    }
  }
}

const unused = [];
for (const [namespace, keys] of Object.entries(fa)) {
  const usedKeys = used.get(namespace) ?? new Set();
  for (const key of keys) {
    const isUsed = [...usedKeys].some((u) => key === u || key.startsWith(u.endsWith(".") ? u : `${u}.`));
    if (!isUsed) unused.push(`${namespace}:${key}`);
  }
}

if (problems.length) {
  console.error(problems.join("\n"));
  console.error(`\ni18n check failed: ${problems.length} problem(s).`);
  process.exit(1);
}
if (unused.length && process.argv.includes("--unused")) {
  console.warn(`Possibly unused keys (dynamic keys are not detected):\n  ${unused.join("\n  ")}`);
}
console.log(
  `i18n check passed: fa and en have the same keys, every key used in the code exists` +
    (unused.length ? ` (${unused.length} possibly unused; run with --unused to list).` : "."),
);
