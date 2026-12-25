import { HeroChat } from "@/components/marketing/hero-chat";
import { MagneticButton } from "@/components/animations/MagneticButton";
import { ScrollReveal } from "@/components/animations/ScrollReveal";
import { TiltCard } from "@/components/animations/TiltCard";
import { LinkButton } from "@/components/ui/button";

const points = [
  ["Answers", "Replies from your own FAQs and policies, and says so when it does not know."],
  ["Books", "Offers only times your calendar can honor, then confirms the visit."],
  ["Hands over", "Passes the chat to your team whenever a person is needed."],
];

export default function HomePage() {
  return (
    <>
      <section className="mx-auto grid overflow-x-clip min-h-[calc(100svh-4.5rem)] max-w-6xl items-center gap-12 px-4 py-12 sm:px-6 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <h1 style={{ "--d": 0 } as React.CSSProperties} className="rise font-display text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl">
            <span className="gradient-text">Your front desk, always answering.</span>
          </h1>
          <p style={{ "--d": 2 } as React.CSSProperties} className="rise mt-5 max-w-md text-lg text-slate">
            Patients ask, Maya replies and books a real slot, day or night. You keep the final say.
          </p>
          <div style={{ "--d": 4 } as React.CSSProperties} className="rise mt-8">
            <MagneticButton>
              <LinkButton href="/register">Get started</LinkButton>
            </MagneticButton>
          </div>
        </div>
        <div style={{ "--d": 3 } as React.CSSProperties} className="rise">
          <HeroChat />
        </div>
      </section>

      <section className="border-t border-line">
        <ul className="mx-auto grid max-w-6xl gap-5 px-4 py-14 sm:px-6 md:grid-cols-3">
          {points.map(([title, text], i) => (
            <li key={title}>
              <ScrollReveal delay={i * 0.12} className="h-full">
                <TiltCard className="h-full rounded-xl">
                  <div className="panel h-full rounded-xl p-5">
                    <h2 className="font-display text-xl font-bold">{title}</h2>
                    <p className="mt-2 text-slate">{text}</p>
                  </div>
                </TiltCard>
              </ScrollReveal>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
