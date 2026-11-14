import i18n from "i18next";
import { initReactI18next } from "react-i18next";

export type Language = "fa" | "en";

export const LANGUAGES: Language[] = ["fa", "en"];
const STORAGE_KEY = "language";
const DEFAULT_LANGUAGE: Language = "fa";

// Every file in src/locales/<language>/<namespace>.json is loaded automatically.
const files = import.meta.glob<{ default: Record<string, unknown> }>("../locales/*/*.json", {
  eager: true,
});

const resources: Record<string, Record<string, Record<string, unknown>>> = {};
for (const [path, module] of Object.entries(files)) {
  const match = path.match(/locales\/(\w+)\/(\w+)\.json$/);
  if (!match) continue;
  const [, language, namespace] = match;
  resources[language] ??= {};
  resources[language][namespace] = module.default;
}

function readStoredLanguage(): Language {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "fa" || stored === "en") return stored;
  } catch {
    // Storage can be unavailable (private mode); fall back to the default.
  }
  return DEFAULT_LANGUAGE;
}

/** Keeps <html lang dir> in sync with the active language. */
function applyDocumentLanguage(language: string) {
  const html = document.documentElement;
  html.lang = language;
  html.dir = language === "fa" ? "rtl" : "ltr";
}

i18n.use(initReactI18next).init({
  resources,
  lng: readStoredLanguage(),
  fallbackLng: DEFAULT_LANGUAGE,
  defaultNS: "common",
  ns: Object.keys(resources[DEFAULT_LANGUAGE] ?? {}),
  interpolation: { escapeValue: false },
  returnNull: false,
});

applyDocumentLanguage(i18n.language);

i18n.on("languageChanged", (language) => {
  applyDocumentLanguage(language);
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    // Ignore storage errors; the language still changes for this page.
  }
});

export default i18n;
