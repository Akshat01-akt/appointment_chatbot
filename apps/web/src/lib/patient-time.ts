import { addDays, isoDate, zonedParts } from "@/lib/time";

export type Day = { ymd: string; weekday: number; label: string; dayOfMonth: number; month: string };

const weekdayShort = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const monthShort = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** The next `count` calendar days at the clinic, starting today (in the clinic's timezone). */
export function nextDays(timeZone: string, count = 14): Day[] {
  const today = zonedParts(new Date(), timeZone);
  return Array.from({ length: count }, (_, i) => {
    const d = addDays(today, i);
    const weekday = (new Date(Date.UTC(d.year, d.month - 1, d.day)).getUTCDay() + 6) % 7;
    return {
      ymd: isoDate(d),
      weekday,
      label: weekdayShort[weekday],
      dayOfMonth: d.day,
      month: monthShort[d.month - 1],
    };
  });
}

export type Period = "Morning" | "Afternoon" | "Evening";

export function periodOf(instant: string, timeZone: string): Period {
  const { hour } = zonedParts(instant, timeZone);
  return hour < 12 ? "Morning" : hour < 17 ? "Afternoon" : "Evening";
}

export const WEEKDAYS = weekdayShort;
