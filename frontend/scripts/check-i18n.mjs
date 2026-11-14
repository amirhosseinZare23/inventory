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

if (problems.length) {
  console.error(problems.join("\n"));
  console.error(`\ni18n check failed: ${problems.length} problem(s).`);
  process.exit(1);
}
console.log("i18n check passed: fa and en have the same keys.");
