export type Role = "owner" | "admin" | "receptionist_manager" | "staff";

export type User = {
  id: string;
  email: string;
  full_name: string;
  email_verified: boolean;
  is_platform_admin: boolean;
};

export type Membership = {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: Role;
};

export type Me = { user: User; memberships: Membership[] };

export type Organization = {
  id: string;
  name: string;
  slug: string;
  timezone: string;
  industry: string | null;
};

export type Member = { user_id: string; email: string; full_name: string; role: Role };

export type Location = { id: string; name: string; address: string | null; timezone: string };

export const roleLabels: Record<Role, string> = {
  owner: "Owner",
  admin: "Admin",
  receptionist_manager: "Receptionist manager",
  staff: "Staff",
};

export type Service = {
  id: string;
  name: string;
  description: string | null;
  duration_minutes: number;
  buffer_before_minutes: number;
  buffer_after_minutes: number;
  price_minor: number;
  currency: string;
  lead_time_minutes: number;
  max_advance_days: number;
  cancellation_window_hours: number;
  is_active: boolean;
};

export type StaffMember = {
  id: string;
  name: string;
  title: string | null;
  email: string | null;
  is_active: boolean;
  service_ids: string[];
};

export type WeeklyRule = { weekday: number; start_time: string; end_time: string };
export type TimeOff = { id: string; starts_at: string; ends_at: string; reason: string | null };
export type Slot = { staff_id: string; start_at: string; end_at: string };

export type Appointment = {
  id: string;
  status: "confirmed" | "cancelled" | "completed" | "no_show";
  start_at: string;
  end_at: string;
  service_id: string;
  service_name: string;
  staff_id: string;
  staff_name: string;
  customer_id: string;
  customer_name: string;
  customer_email: string | null;
  notes: string | null;
};

export const weekdayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** Mirrors the backend permission map so the UI hides what the API would refuse. */
const writers = {
  services: ["owner", "admin"],
  staff: ["owner", "admin"],
  appointments: ["owner", "admin", "receptionist_manager"],
} as const;
export function canWrite(role: Role | undefined, area: keyof typeof writers): boolean {
  return role !== undefined && (writers[area] as readonly string[]).includes(role);
}

export type ReceptionistConfig = {
  name: string;
  greeting: string;
  tone: "friendly" | "professional" | "casual";
  language: string;
  fallback_message: string;
  handoff_instructions: string | null;
  status: "draft" | "published" | "paused";
  published_at: string | null;
};

export type KnowledgeDoc = {
  id: string;
  title: string;
  kind: "faq" | "text" | "file";
  source_name: string | null;
  status: "processing" | "ready" | "failed";
  error: string | null;
  chunk_count: number;
  content: string;
};

export type SearchHit = { document_id: string; title: string; text: string; score: number };

export type ConversationStatus = "ai" | "human" | "resolved";

export type ConversationSummary = {
  id: string;
  channel: "web" | "preview";
  status: ConversationStatus;
  customer_name: string | null;
  customer_email: string | null;
  handoff_reason: string | null;
  last_message_at: string | null;
  preview: string | null;
};

export type ChatMessage = {
  id: string;
  role: "customer" | "assistant" | "staff";
  content: string;
  created_at: string;
};

export type ConversationDetail = ConversationSummary & { messages: ChatMessage[] };

export type PreviewReply = {
  reply: string;
  conversation_id: string;
  status: ConversationStatus;
  tool_trace: { tool?: string; event?: string; error?: boolean | string; result?: Record<string, unknown> }[];
};
