export function Step({
  index,
  title,
  value,
  state,
  onEdit,
  children,
}: {
  index: number;
  title: string;
  value?: string;
  state: "locked" | "active" | "done";
  onEdit: () => void;
  children: React.ReactNode;
}) {
  const open = state === "active";
  return (
    <section
      aria-labelledby={`step-${index}`}
      className={`panel stagger mb-3 ${
        open ? "border-booked! shadow-[0_8px_28px_-14px_var(--booked)]!" : ""
      } ${state === "locked" ? "opacity-60" : ""}`}
    >
      <h2 id={`step-${index}`} className="m-0">
        <button
          type="button"
          disabled={state !== "done"}
          onClick={onEdit}
          aria-expanded={open}
          className="flex w-full items-center gap-3 px-4 py-3.5 text-left disabled:cursor-default"
        >
          <span
            aria-hidden
            className={`grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 text-sm font-semibold transition-colors duration-300 ${
              state === "done"
                ? "pop border-booked bg-booked text-on-booked"
                : open
                  ? "border-booked text-booked"
                  : "border-line text-slate"
            }`}
          >
            {state === "done" ? "✓" : index + 1}
          </span>
          <span className="font-semibold">{title}</span>
          {state === "done" ? (
            <>
              <span className="ml-auto truncate text-sm text-slate">{value}</span>
              <span className="shrink-0 rounded-lg bg-booked-soft px-3 py-1 text-sm font-semibold text-ink transition-colors hover:bg-booked hover:text-on-booked">Change</span>
            </>
          ) : null}
        </button>
      </h2>
      <div className="step-body" data-open={open}>
        <div className="overflow-hidden" inert={!open}>
          <div className="px-4 pb-5">{children}</div>
        </div>
      </div>
    </section>
  );
}
