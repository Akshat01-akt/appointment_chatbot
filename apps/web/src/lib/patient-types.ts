export type PatientService = {
  id: string;
  name: string;
  description: string | null;
  duration_minutes: number;
  price_minor: number;
  currency: string;
};

export type PatientDoctor = {
  id: string;
  name: string;
  title: string | null;
  specialty: string | null;
  qualifications: string[];
  service_ids: string[];
  working_weekdays: number[]; // 0 = Monday
};

export type Catalog = {
  clinic: { name: string; timezone: string };
  services: PatientService[];
  doctors: PatientDoctor[];
};

export type Slot = { staff_id: string; start_at: string };
export type Faq = { question: string; answer: string };

export type Contact = {
  name: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  hours: { weekday: number; spans: { start: string; end: string }[] }[];
  locations: { name: string; address: string | null; phone: string | null; email: string | null }[];
};

export type PatientMe = { email: string; name: string | null };

export type PatientAppointment = {
  id: string;
  status: "confirmed" | "cancelled" | "completed" | "no_show";
  service_id: string;
  staff_id: string;
  service_name: string;
  doctor_name: string;
  start_at: string;
  end_at: string;
  can_change: boolean;
};

export type BookingBody = {
  service_id: string;
  staff_id?: string;
  start_at: string;
  name: string;
  phone?: string;
  email?: string; // guests only: the clinic reaches them here
  consent: true;
};

export type CallbackBody = {
  name: string;
  phone: string;
  email?: string;
  message?: string;
  preferred_time?: string;
  consent: true;
};

export type WidgetConfig = { business_name: string; receptionist_name: string; greeting: string; language: string };
export type ChatReply = { reply: string; conversation_token: string; status: "ai" | "human" | "resolved" };
export type ChatMessage = { id: string; role: "customer" | "assistant" | "staff"; content: string; created_at: string };
