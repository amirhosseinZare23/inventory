import { describe, expect, it } from "vitest";

import { formatMoney, formatNumber, toEnglishDigits } from "./format";
import { jalaliToGregorian, parseJalali } from "./jalali";

describe("format", () => {
  it("uses Persian digits in Persian and Western digits in English", () => {
    expect(formatNumber("1234.5", "fa")).toBe("۱٬۲۳۴٫۵");
    expect(formatNumber("1234.5", "en")).toBe("1,234.5");
  });

  it("always shows two decimals for money", () => {
    expect(formatMoney("18", "en")).toBe("18.00");
  });

  it("converts Persian and Arabic digits typed by the user", () => {
    expect(toEnglishDigits("۱۲٫۵۰")).toBe("12.50");
    expect(toEnglishDigits("٣٤")).toBe("34");
  });
});

describe("jalali", () => {
  it("converts known dates", () => {
    expect(jalaliToGregorian(1404, 1, 1)).toEqual({ gy: 2025, gm: 3, gd: 21 });
    expect(parseJalali("۱۴۰۵/۰۸/۲۳", toEnglishDigits)).toBe("2026-11-14");
  });

  it("rejects invalid dates", () => {
    expect(parseJalali("1405/13/01", toEnglishDigits)).toBeNull();
    expect(parseJalali("1405/07/31", toEnglishDigits)).toBeNull();
    expect(parseJalali("hello", toEnglishDigits)).toBeNull();
  });
});
