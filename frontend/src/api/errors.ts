import axios from "axios";
import type { TFunction } from "i18next";
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

type ErrorItem = { code: string; message: string };
type ApiErrorBody = {
  error?: { code?: string; message?: string; details?: Record<string, unknown> };
};

export type ParsedApiError = {
  /** Stable code from the API, or network_error / unknown. */
  code: string;
  /** Translated general message. */
  message: string;
  /** Translated message per field, for validation errors. */
  fields: Record<string, string>;
  /** Raw details from the API (for example available stock). */
  details: Record<string, unknown>;
  status?: number;
};

function isErrorItemList(value: unknown): value is ErrorItem[] {
  return Array.isArray(value) && value.length > 0 && typeof value[0]?.code === "string";
}

/** Converts any thrown value into a translated, structured error. */
export function parseApiError(error: unknown, t: TFunction): ParsedApiError {
  if (!axios.isAxiosError(error)) {
    return { code: "unknown", message: t("errors:unknown"), fields: {}, details: {} };
  }
  if (!error.response) {
    return { code: "network_error", message: t("errors:network_error"), fields: {}, details: {} };
  }

  const body = (error.response.data ?? {}) as ApiErrorBody;
  const code = body.error?.code ?? (error.response.status >= 500 ? "server_error" : "unknown");
  const details = body.error?.details ?? {};
  const message = t(`errors:${code}`, { defaultValue: body.error?.message ?? t("errors:unknown") });

  const fields: Record<string, string> = {};
  if (code === "validation_error") {
    for (const [field, value] of Object.entries(details)) {
      if (isErrorItemList(value)) {
        const item = value[0];
        fields[field] = t(`errors:field.${item.code}`, { defaultValue: item.message });
      }
    }
  }
  return { code, message, fields, details, status: error.response.status };
}

/** Shows API field errors under the matching form inputs. Returns the fields that were set. */
export function applyFieldErrors<T extends FieldValues>(
  parsed: ParsedApiError,
  setError: UseFormSetError<T>,
  knownFields: readonly string[],
): string[] {
  const applied: string[] = [];
  for (const [field, message] of Object.entries(parsed.fields)) {
    if (knownFields.includes(field)) {
      setError(field as Path<T>, { type: "server", message });
      applied.push(field);
    }
  }
  return applied;
}

/**
 * Text of a react-hook-form field error. Client-side (zod) messages are translation keys;
 * server messages set with applyFieldErrors are already translated.
 */
export function fieldMessage(
  error: { message?: string; type?: string } | undefined,
  t: TFunction,
): string | undefined {
  if (!error?.message) return undefined;
  return error.type === "server" ? error.message : t(error.message);
}
