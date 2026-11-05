export type Role = "owner" | "clinic_admin" | "branch_admin" | "doctor" | "receptionist";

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

export type Member = {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  staff_id: string | null;
  grant_staff_ids: string[];
  location_ids: string[];
};

export type Location = {
  id: string;
  name: string;
  address: string | null;
  timezone: string;
  phone: string | null;
  email: string | null;
  is_active: boolean;
};

export const roleLabels: Record<Role, string> = {
  owner: "Owner",
  clinic_admin: "Clinic admin",
  branch_admin: "Branch admin",
  doctor: "Doctor",
  receptionist: "Receptionist",
};

/** Mirrors the backend: which roles a member may hand out, and whose access they may change. */
export function canAssign(actor: Role | undefined, role: Role): boolean {
  if (actor === "owner") return true;
  if (actor === "clinic_admin") return role !== "owner";
  if (actor === "branch_admin") return role === "doctor" || role === "receptionist";
  return false;
}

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
  specialty_id: string | null;
  qualification_ids: string[];
};

export type StarterService = { id: string; name: string; description: string | null; duration_minutes: number };
/** `organization_id` is null for the shared list and set for a clinic's own entry. */
export type Specialty = {
  id: string;
  organization_id: string | null;
  name: string;
  slug: string;
  keywords: string[];
  symptoms: string[];
  wording_notes: string | null;
  intake_questions: string[];
  is_active: boolean;
  starter_services: StarterService[];
};
export type Qualification = { id: string; organization_id: string | null; name: string; field: string | null };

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
  organization: ["owner", "clinic_admin"],
  locations: ["owner", "clinic_admin"],
  services: ["owner", "clinic_admin"],
  staff: ["owner", "clinic_admin", "branch_admin"],
  masters: ["owner", "clinic_admin"],
  appointments: ["owner", "clinic_admin", "branch_admin", "doctor", "receptionist"],
  receptionist: ["owner", "clinic_admin"],
  conversations: ["owner", "clinic_admin", "branch_admin", "receptionist"],
  members: ["owner", "clinic_admin", "branch_admin"],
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

export type MailProvider = "gmail" | "outlook" | "custom";
export type MailSettings = {
  provider: MailProvider;
  username: string;
  from_email: string;
  from_name: string | null;
  smtp_host: string;
  smtp_port: number;
  smtp_security: "starttls" | "ssl";
  has_password: boolean;
  status: "ok" | "failed" | null;
  last_error: string | null;
  last_checked_at: string | null;
};
export type MailTestResult = { ok: boolean; sent_to: string; error: string | null };

export type EmailBranding = {
  clinic_name: string;
  logo_url: string | null;
  sender_name: string | null;
  support_email: string | null;
  clinic_phone: string | null;
  clinic_address: string | null;
  clinic_website: string | null;
  primary_color: string | null;
};
export type EmailTemplate = {
  type: string;
  name: string;
  subject: string;
  body: string;
  is_custom: boolean;
  variables: string[];
  required: string[];
};
export type EmailSettings = { branding: EmailBranding; templates: EmailTemplate[] };
export type EmailPreview = { subject: string; text: string; html: string };


export type VoiceLine = {
  id: string;
  phone_number: string;
  transfer_number: string | null;
  location_id: string | null;
  language: "en" | "hi";
  recording_enabled: boolean;
  is_active: boolean;
};
export type VoiceCallRow = {
  id: string;
  conversation_id: string;
  caller_number: string;
  status: "in_progress" | "completed" | "handoff" | "emergency";
  started_at: string;
  duration_seconds: number;
};
export type VoiceCallList = { calls: VoiceCallRow[]; minutes_this_month: number };
export type VoiceCallDetail = VoiceCallRow & { messages: { id: string; role: "customer" | "assistant" | "staff"; content: string }[] };

export type AppNotification = {
  id: string;
  kind: string;
  title: string;
  body: string;
  link: string;
  created_at: string;
  read: boolean;
};
export type NotificationPage = { items: AppNotification[]; next_cursor: string | null };
