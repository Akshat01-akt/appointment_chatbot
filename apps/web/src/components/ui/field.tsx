import type { ComponentProps } from "react";

type FieldProps = ComponentProps<"input"> & { label: string; error?: string };

export function Field({ label, error, id, ...props }: FieldProps) {
  const errorId = `${id}-error`;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm placeholder:text-slate aria-[invalid=true]:border-danger"
        {...props}
      />
      {error ? (
        <p id={errorId} className="text-sm text-danger">
          {error}
        </p>
      ) : null}
    </div>
  );
}
