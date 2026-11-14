import { z } from "zod";

import { toEnglishDigits } from "./format";

/**
 * A decimal typed by the user, possibly with Persian digits. The API receives a string
 * with Western digits ("12.50"), never a JavaScript float.
 */
export function decimalString(decimals: number, { allowNegative = false, required = true } = {}) {
  const sign = allowNegative ? "-?" : "";
  const pattern = new RegExp(`^${sign}\\d+(\\.\\d{1,${decimals}})?$`);
  return z
    .string()
    .transform((value) => toEnglishDigits(value).trim())
    .refine((value) => (required ? value !== "" : true), "errors:field.required")
    .refine((value) => value === "" || pattern.test(value), "errors:field.invalid");
}

export const requiredText = (max: number) =>
  z.string().trim().min(1, "errors:field.required").max(max, "errors:field.max_length");

export const optionalText = (max: number) => z.string().trim().max(max, "errors:field.max_length");
