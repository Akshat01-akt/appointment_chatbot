import { HeroDemo } from "@/components/marketing/hero-demo";
import { LinkButton } from "@/components/ui/button";
import { MagneticButton } from "@/components/animations/MagneticButton";
import { ScrollReveal } from "@/components/animations/ScrollReveal";
import { TiltCard } from "@/components/animations/TiltCard";

const handles = [
  ["Answers questions", "Replies from your own FAQs, policies and documents, and says so when it does not know."],
  ["Books real slots", "Offers only times your staff calendars can honor, then confirms before it books."],
  ["Changes and cancels", "Reschedules and cancels within the rules you set, for the right customer only."],
  ["Hands over to your team", "Passes the conversation to a person when a question needs one."],
  ["Follows up", "Sends confirmations and reminders so fewer appointments are missed."],
];

const setup = [
  ["Add your services and staff", "Durations, prices, working hours and days off."],
  ["Set your rules", "Notice periods, cancellation windows and what the receptionist may say."],
  ["Put the chat on your site", "Paste one snippet. Your customers can start talking straight away."],
];

export default function HomePage() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-4 pb-16 pt-14 sm:px-6 sm:pt-20">
        <h1 style={{ "--d": 0 } as React.CSSProperties} className="rise max-w-3xl font-display text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl">
          <span className="gradient-text">Your front desk, answering every message.</span>
        </h1>
        <p style={{ "--d": 2 } as React.CSSProperties} className="rise mt-5 max-w-xl text-lg text-slate">
          Customers ask about your services and book real appointment slots on your website, at any
          hour. You keep the calendar, the rules and the final say.
        </p>
        <div style={{ "--d": 4 } as React.CSSProperties} className="rise mt-7 flex flex-wrap gap-3">
          <MagneticButton>
            <LinkButton href="/register">Start free</LinkButton>
          </MagneticButton>
        </div>
        <div style={{ "--d": 6 } as React.CSSProperties} className="rise mt-12">
          <TiltCard max={3}>
            <HeroDemo />
          </TiltCard>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="reveal mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 md:grid-cols-[1fr_1.4fr]">
          <h2 className="font-display text-3xl font-bold tracking-tight">
            What the receptionist handles
          </h2>
          <dl className="divide-y divide-line border-y border-line">
            {handles.map(([term, text]) => (
              <div key={term} className="grid gap-1 py-4 sm:grid-cols-[11rem_1fr] sm:gap-6">
                <dt className="font-semibold">{term}</dt>
                <dd className="text-slate">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="border-t border-line bg-surface/70 backdrop-blur-sm">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="max-w-xl font-display text-3xl font-bold tracking-tight">
            Set up in an afternoon
          </h2>
          <ol className="reveal mt-8 grid gap-6 md:grid-cols-3">
            {setup.map(([title, text], i) => (
              <li key={title} className="rounded-xl">
                <ScrollReveal delay={i * 0.12} className="h-full">
                <TiltCard className="h-full rounded-xl">
                <div className="panel flex h-full gap-4 rounded-xl p-4">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-line text-sm font-semibold">
                  {i + 1}
                </span>
                <div>
                  <h3 className="font-semibold">{title}</h3>
                  <p className="mt-1 text-slate">{text}</p>
                </div>
                </div>
                </TiltCard>
                </ScrollReveal>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="reveal mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-4 py-14 sm:px-6">
          <h2 className="max-w-lg font-display text-3xl font-bold tracking-tight">
            Stop losing bookings to unanswered messages.
          </h2>
          <MagneticButton>
            <LinkButton href="/register">Create your receptionist</LinkButton>
          </MagneticButton>
        </div>
      </section>
    </>
  );
}
