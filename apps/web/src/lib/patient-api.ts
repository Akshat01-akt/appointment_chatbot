import { useQuery } from "@tanstack/react-query";

import { api, ApiError } from "@/lib/api";
import type {
  BookingBody,
  CallbackBody,
  Catalog,
  ChatMessage,
  ChatReply,
  Contact,
  Faq,
  PatientAppointment,
  PatientMe,
  Slot,
  WidgetConfig,
} from "@/lib/patient-types";

/** Every call is scoped by the clinic slug in the URL; the API decides what that clinic exposes. */
export function patientApi(slug: string) {
  const base = `/public/${encodeURIComponent(slug)}`;
  return {
    catalog: () => api<Catalog>(`${base}/catalog`),
    faqs: () => api<Faq[]>(`${base}/faqs`),
    contact: () => api<Contact>(`${base}/contact`),
    widget: () => api<WidgetConfig>(`${base}/widget-config`),
    availability: (serviceId: string, date: string, staffId?: string, movingId?: string) => {
      const q = new URLSearchParams({ service_id: serviceId, date });
      if (staffId) q.set("staff_id", staffId);
      if (movingId) q.set("exclude_appointment_id", movingId); // the visit being moved does not block times
      return api<Slot[]>(`${base}/availability?${q}`);
    },
    requestCode: (email: string) => api(`${base}/patient/otp`, { body: { email } }),
    verifyCode: (email: string, code: string) => api<PatientMe>(`${base}/patient/verify`, { body: { email, code } }),
    me: () => api<PatientMe>(`${base}/patient/me`),
    logout: () => api(`${base}/patient/logout`, { method: "POST" }),
    appointments: () => api<PatientAppointment[]>(`${base}/patient/appointments`),
    book: (body: BookingBody) => api<PatientAppointment>(`${base}/patient/appointments`, { body }),
    guestBook: (body: BookingBody) => api<PatientAppointment>(`${base}/patient/appointments/guest`, { body }),
    cancel: (id: string) => api<PatientAppointment>(`${base}/patient/appointments/${id}/cancel`, { body: {} }),
    reschedule: (id: string, startAt: string, staffId?: string) =>
      api<PatientAppointment>(`${base}/patient/appointments/${id}/reschedule`, {
        body: { start_at: startAt, staff_id: staffId },
      }),
    callback: (body: CallbackBody) => api<{ reference: string }>(`${base}/callback-request`, { body }),
    chat: (message: string, token?: string) =>
      api<ChatReply>(`${base}/chat`, { body: { message, conversation_token: token } }),
    history: (token: string) =>
      api<ChatMessage[]>(`${base}/chat/history`, { headers: { "X-Conversation-Token": token } }),
  };
}

export const patientKeys = {
  catalog: (slug: string) => ["patient", slug, "catalog"] as const,
  me: (slug: string) => ["patient", slug, "me"] as const,
  appointments: (slug: string) => ["patient", slug, "appointments"] as const,
  availability: (slug: string, serviceId: string, date: string, staffId?: string, movingId?: string) =>
    ["patient", slug, "availability", serviceId, date, staffId ?? "any", movingId ?? "new"] as const,
};

export function useCatalog(slug: string) {
  return useQuery({ queryKey: patientKeys.catalog(slug), queryFn: patientApi(slug).catalog, retry: false });
}

export function useFaqs(slug: string) {
  return useQuery({ queryKey: ["patient", slug, "faqs"], queryFn: patientApi(slug).faqs, retry: false });
}

export function useContact(slug: string) {
  return useQuery({ queryKey: ["patient", slug, "contact"], queryFn: patientApi(slug).contact, retry: false });
}

/** The signed-in patient, or null when signed out (a 401 is an answer, not an error). */
export function useMe(slug: string) {
  return useQuery({
    queryKey: patientKeys.me(slug),
    queryFn: async () => {
      try {
        return await patientApi(slug).me();
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    retry: false,
  });
}

export function useMyAppointments(slug: string, enabled: boolean) {
  return useQuery({
    queryKey: patientKeys.appointments(slug),
    queryFn: patientApi(slug).appointments,
    enabled,
    retry: false,
  });
}

export function useAvailability(
  slug: string,
  serviceId: string | undefined,
  date: string | undefined,
  staffId?: string,
  movingId?: string,
) {
  return useQuery({
    queryKey: patientKeys.availability(slug, serviceId ?? "", date ?? "", staffId, movingId),
    queryFn: () => patientApi(slug).availability(serviceId!, date!, staffId, movingId),
    enabled: Boolean(serviceId && date),
    staleTime: 10_000,
    retry: false,
  });
}
