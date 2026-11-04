"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  Appointment,
  ConversationDetail,
  ConversationStatus,
  ConversationSummary,
  EmailSettings,
  KnowledgeDoc,
  ReceptionistConfig,
  Location,
  MailSettings,
  Me,
  Member,
  Organization,
  Qualification,
  Service,
  Slot,
  Specialty,
  StaffMember,
  TimeOff,
  VoiceCallDetail,
  VoiceCallList,
  VoiceLine,
  WeeklyRule,
} from "@/lib/types";

export const useMe = (enabled = true) =>
  useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/auth/me"), retry: false, enabled });

export const useOrganization = () =>
  useQuery({ queryKey: ["organization"], queryFn: () => api<Organization>("/organizations/me") });

export const useMembers = (enabled: boolean) =>
  useQuery({
    queryKey: ["members"],
    queryFn: () => api<Member[]>("/organizations/me/members"),
    enabled,
  });

export const useLocations = () =>
  useQuery({ queryKey: ["locations"], queryFn: () => api<Location[]>("/locations") });

export const useServices = () =>
  useQuery({ queryKey: ["services"], queryFn: () => api<Service[]>("/services") });

export const useStaff = () =>
  useQuery({ queryKey: ["staff"], queryFn: () => api<StaffMember[]>("/staff") });

export const useSpecialties = () =>
  useQuery({ queryKey: ["masters", "specialties"], queryFn: () => api<Specialty[]>("/masters/specialties") });

export const useQualifications = () =>
  useQuery({ queryKey: ["masters", "qualifications"], queryFn: () => api<Qualification[]>("/masters/qualifications") });

export const useWeeklyRules = (staffId: string) =>
  useQuery({
    queryKey: ["staff", staffId, "availability"],
    queryFn: () => api<{ rules: WeeklyRule[] }>(`/staff/${staffId}/availability`),
  });

export const useTimeOff = (staffId: string) =>
  useQuery({
    queryKey: ["staff", staffId, "exceptions"],
    queryFn: () => api<TimeOff[]>(`/staff/${staffId}/exceptions`),
  });

export const useAppointments = (from: string, to: string) =>
  useQuery({
    queryKey: ["appointments", from, to],
    queryFn: () => api<Appointment[]>(`/appointments?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`),
  });

export const useSlots = (serviceId: string | undefined, date: string | undefined, staffId?: string) =>
  useQuery({
    queryKey: ["slots", serviceId, date, staffId],
    queryFn: () =>
      api<Slot[]>(
        `/availability?service_id=${serviceId}&date=${date}${staffId ? `&staff_id=${staffId}` : ""}`,
      ),
    enabled: Boolean(serviceId && date),
  });

export const useReceptionist = () =>
  useQuery({ queryKey: ["receptionist"], queryFn: () => api<ReceptionistConfig>("/receptionist") });

export const useKnowledge = () =>
  useQuery({
    queryKey: ["knowledge"],
    queryFn: () => api<KnowledgeDoc[]>("/knowledge/documents"),
  });

export const useConversations = (status: ConversationStatus | "all") =>
  useQuery({
    queryKey: ["conversations", status],
    queryFn: () => api<ConversationSummary[]>(`/conversations${status === "all" ? "" : `?status_filter=${status}`}`),
    refetchInterval: 10_000, // new customer messages arrive without a refresh
  });

export const useConversation = (id: string | null) =>
  useQuery({
    queryKey: ["conversation", id],
    queryFn: () => api<ConversationDetail>(`/conversations/${id}`),
    enabled: id !== null,
    refetchInterval: 5_000,
  });

export const useMailSettings = (enabled: boolean) =>
  useQuery({
    queryKey: ["mail-settings"],
    queryFn: () => api<MailSettings | null>("/organizations/me/mail"),
    enabled,
  });

export const useEmailSettings = (enabled: boolean) =>
  useQuery({
    queryKey: ["email-settings"],
    queryFn: () => api<EmailSettings>("/organizations/me/email-templates"),
    enabled,
  });


export const useVoiceLines = () =>
  useQuery({ queryKey: ["voice-lines"], queryFn: () => api<VoiceLine[]>("/voice/lines") });

export const useVoiceCalls = () =>
  useQuery({ queryKey: ["voice-calls"], queryFn: () => api<VoiceCallList>("/voice/calls"), refetchInterval: 15_000 });

export const useVoiceCall = (id: string | null) =>
  useQuery({ queryKey: ["voice-call", id], queryFn: () => api<VoiceCallDetail>(`/voice/calls/${id}`), enabled: id !== null });
