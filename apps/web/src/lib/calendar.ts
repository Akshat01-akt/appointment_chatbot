/** A calendar file (.ics) for one visit. It opens in Google, Apple and Outlook calendars. */

type Visit = { id: string; title: string; start: string; end: string; location?: string; description?: string };

const stamp = (iso: string) => new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
const escape = (text: string) => text.replace(/\\/g, "\\\\").replace(/;/g, "\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");

export function buildIcs(v: Visit): string {
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//AI Receptionist//Booking//EN",
    "BEGIN:VEVENT",
    `UID:${v.id}@ai-receptionist`,
    `DTSTAMP:${stamp(new Date().toISOString())}`,
    `DTSTART:${stamp(v.start)}`,
    `DTEND:${stamp(v.end)}`,
    `SUMMARY:${escape(v.title)}`,
    ...(v.location ? [`LOCATION:${escape(v.location)}`] : []),
    ...(v.description ? [`DESCRIPTION:${escape(v.description)}`] : []),
    "BEGIN:VALARM",
    "TRIGGER:-PT1H",
    "ACTION:DISPLAY",
    `DESCRIPTION:${escape(v.title)}`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  return lines.join("\r\n") + "\r\n";
}

export function downloadIcs(filename: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/calendar;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
