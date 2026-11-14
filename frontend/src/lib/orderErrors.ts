import type { TFunction } from "i18next";
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import type { ParsedApiError } from "@/api/errors";

type ErrorItem = { code: string; message: string };

/**
 * Applies nested API errors of order lines (`details.items[i].product`) and top-level
 * field errors to a react-hook-form form. Returns true when anything was applied.
 */
export function applyOrderErrors<T extends FieldValues>(
  parsed: ParsedApiError,
  setError: UseFormSetError<T>,
  fields: readonly string[],
  t: TFunction,
): boolean {
  if (parsed.code !== "validation_error") return false;
  let applied = false;
  for (const [field, value] of Object.entries(parsed.details)) {
    if (field === "items" && Array.isArray(value)) {
      value.forEach((entry, index) => {
        if (entry && typeof entry === "object" && !("code" in entry)) {
          for (const [name, list] of Object.entries(entry as Record<string, ErrorItem[]>)) {
            const item = list?.[0];
            if (!item) continue;
            setError(`items.${index}.${name}` as Path<T>, {
              type: "server",
              message: t(`errors:field.${item.code}`, { defaultValue: item.message }),
            });
            applied = true;
          }
        } else if (entry && typeof entry === "object" && "code" in entry) {
          const item = entry as ErrorItem;
          setError("items" as Path<T>, {
            type: "server",
            message: t(`errors:field.${item.code}`, { defaultValue: item.message }),
          });
          applied = true;
        }
      });
    } else if (fields.includes(field) && Array.isArray(value) && value[0]?.code) {
      const item = value[0] as ErrorItem;
      setError(field as Path<T>, {
        type: "server",
        message: t(`errors:field.${item.code}`, { defaultValue: item.message }),
      });
      applied = true;
    }
  }
  return applied;
}
