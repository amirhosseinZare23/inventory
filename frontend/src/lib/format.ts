/**
 * Formatting helpers that follow the active language.
 * With the fa-IR locale the browser uses Persian digits and the Persian (Jalali) calendar.
 */

export function localeFor(language: string): string {
  return language === "fa" ? "fa-IR" : "en-US";
}

export function formatNumber(value: number | string | null | undefined, language: string, maxDigits = 3) {
  if (value === null || value === undefined || value === "") return "";
  const number = typeof value === "string" ? Number(value) : value;
  if (Number.isNaN(number)) return String(value);
  return new Intl.NumberFormat(localeFor(language), { maximumFractionDigits: maxDigits }).format(
    number,
  );
}

export function formatMoney(value: number | string | null | undefined, language: string) {
  if (value === null || value === undefined || value === "") return "";
  const number = typeof value === "string" ? Number(value) : value;
  return new Intl.NumberFormat(localeFor(language), {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(number);
}

export function formatDate(value: string | Date | null | undefined, language: string) {
  if (!value) return "";
  const date = typeof value === "string" ? new Date(value) : value;
  return new Intl.DateTimeFormat(localeFor(language), { dateStyle: "medium" }).format(date);
}

export function formatDateTime(value: string | Date | null | undefined, language: string) {
  if (!value) return "";
  const date = typeof value === "string" ? new Date(value) : value;
  return new Intl.DateTimeFormat(localeFor(language), {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

const PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
const ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩";

/** Converts Persian/Arabic digits (and the Persian decimal separator) to Western digits. */
export function toEnglishDigits(value: string): string {
  return value
    .replace(/[۰-۹]/g, (d) => String(PERSIAN_DIGITS.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String(ARABIC_DIGITS.indexOf(d)))
    .replace(/٫/g, ".")
    .replace(/[٬,]/g, "");
}
