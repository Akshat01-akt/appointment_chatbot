import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import { ApiError } from "@/lib/api";

/** Show API validation errors on their fields; return a message for anything else. */
export function applyApiError<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fieldForCode: Record<string, Path<T>> = {},
  visibleFields?: string[],
): string | null {
  if (!(error instanceof ApiError)) return "Something went wrong. Try again.";
  if (error.code === "validation_error" && error.details?.length) {
    // Errors on fields the user cannot see (e.g. an auto-filled timezone) go to the form message.
    const hidden = visibleFields ? error.details.filter((d) => !visibleFields.includes(d.field)) : [];
    for (const d of error.details) {
      if (!hidden.includes(d)) setError(d.field as Path<T>, { message: d.message });
    }
    return hidden.length ? hidden.map((d) => `${d.field}: ${d.message}`).join(" ") : null;
  }
  const field = fieldForCode[error.code];
  if (field) {
    setError(field, { message: error.message });
    return null;
  }
  return error.message;
}
