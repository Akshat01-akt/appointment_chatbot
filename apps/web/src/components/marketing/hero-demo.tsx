const messages = [
  { from: "customer", text: "Can I get a haircut tomorrow around 4?" },
  { from: "receptionist", text: "Tomorrow at 4:00 pm or 4:30 pm with Meera is open. Which suits you?" },
  { from: "customer", text: "4:00 works." },
  { from: "receptionist", text: "To confirm: haircut with Meera, tomorrow at 4:00 pm. Shall I book it?" },
  { from: "customer", text: "Yes, please." },
  { from: "receptionist", text: "Booked. A confirmation is on its way to your email." },
] as const;

const slots = [
  { time: "2:00 pm", label: "Colour with Anita", taken: true },
  { time: "3:00 pm", label: "Beard trim with Dev", taken: true },
  { time: "4:00 pm", label: "target", taken: false },
  { time: "4:30 pm", label: "Open", taken: false },
  { time: "5:00 pm", label: "Open", taken: false },
] as const;

export function HeroDemo() {
  return (
    <div
      className="grid gap-4 md:grid-cols-[1.2fr_1fr]"
      role="img"
      aria-label="Sample conversation in which a customer books a 4:00 pm haircut and the slot changes from open to booked."
    >
      <div className="rounded-lg border border-line bg-surface p-4">
        <p className="mb-3 text-sm text-slate">Sample chat on a salon website</p>
        <ol className="flex flex-col gap-2.5">
          {messages.map((m, i) => (
            <li
              key={m.text}
              style={{ "--i": i } as React.CSSProperties}
              className={`demo-msg max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                m.from === "customer"
                  ? "self-end bg-ink text-bg"
                  : "self-start border border-line bg-bg"
              }`}
            >
              {m.text}
            </li>
          ))}
        </ol>
      </div>

      <div className="rounded-lg border border-line bg-surface p-4">
        <p className="mb-3 text-sm text-slate">Tomorrow, Meera&apos;s calendar</p>
        <ul className="flex flex-col gap-2">
          {slots.map((s) => (
            <li key={s.time} className="grid grid-cols-[4.5rem_1fr] items-stretch gap-3 text-sm">
              <span className="py-2 text-slate">{s.time}</span>
              {s.label === "target" ? (
                <span className="relative block min-h-10">
                  <span className="slot-open absolute inset-0 rounded-md border border-dashed border-line px-3 py-2 text-slate">
                    Open
                  </span>
                  <span className="slot-hold absolute inset-0 rounded-md bg-hold-soft px-3 py-2 text-hold">
                    Held for a customer
                  </span>
                  <span className="slot-booked absolute inset-0 rounded-md bg-booked px-3 py-2 font-semibold text-on-booked">
                    Haircut, booked
                  </span>
                </span>
              ) : s.taken ? (
                <span className="rounded-md bg-booked-soft px-3 py-2 text-ink">{s.label}</span>
              ) : (
                <span className="rounded-md border border-dashed border-line px-3 py-2 text-slate">
                  {s.label}
                </span>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
