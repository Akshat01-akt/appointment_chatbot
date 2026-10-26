import { PageHeader } from "@/components/dashboard/page-header";
import { WeekCalendar } from "@/components/dashboard/week-calendar";

export default function CalendarPage() {
  return (
    <>
      <PageHeader title="Calendar" description="This week's appointments across your team." />
      <WeekCalendar />
    </>
  );
}
