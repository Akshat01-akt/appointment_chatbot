import '../../core/permissions.dart';

enum ConversationStatus { ai, human, resolved }

ConversationStatus conversationStatusFrom(String s) => switch (s) {
      'human' => ConversationStatus.human,
      'resolved' => ConversationStatus.resolved,
      _ => ConversationStatus.ai,
    };

class ConversationSummary {
  const ConversationSummary({required this.id, required this.channel, required this.status, required this.customerName, required this.customerEmail, required this.handoffReason, required this.lastMessageAt, required this.preview});

  factory ConversationSummary.fromJson(Map<String, dynamic> j) => ConversationSummary(
        id: j['id'] as String,
        channel: j['channel'] as String? ?? 'web',
        status: conversationStatusFrom(j['status'] as String),
        customerName: j['customer_name'] as String?,
        customerEmail: j['customer_email'] as String?,
        handoffReason: j['handoff_reason'] as String?,
        lastMessageAt: j['last_message_at'] == null ? null : DateTime.parse(j['last_message_at'] as String),
        preview: j['preview'] as String?,
      );

  final String id;
  final String channel;
  final ConversationStatus status;
  final String? customerName;
  final String? customerEmail;
  final String? handoffReason;
  final DateTime? lastMessageAt;
  final String? preview;

  String get who => customerName ?? 'Website visitor';
}

class ChatMessage {
  const ChatMessage({required this.id, required this.role, required this.content, required this.createdAt});

  factory ChatMessage.fromJson(Map<String, dynamic> j) =>
      ChatMessage(id: j['id'] as String, role: j['role'] as String, content: j['content'] as String, createdAt: DateTime.parse(j['created_at'] as String));

  final String id;
  final String role; // customer, assistant or staff
  final String content;
  final DateTime createdAt;
}

class ConversationDetail {
  const ConversationDetail({required this.summary, required this.messages});

  factory ConversationDetail.fromJson(Map<String, dynamic> j) => ConversationDetail(
        summary: ConversationSummary.fromJson(j),
        messages: [for (final m in j['messages'] as List) ChatMessage.fromJson(m as Map<String, dynamic>)],
      );

  final ConversationSummary summary;
  final List<ChatMessage> messages;
}

class VoiceLine {
  const VoiceLine({required this.id,
    required this.phoneNumber, required this.transferNumber, required this.language, required this.recordingEnabled, required this.isActive});

  factory VoiceLine.fromJson(Map<String, dynamic> j) => VoiceLine(
        id: j['id'] as String,
        phoneNumber: j['phone_number'] as String,
        transferNumber: j['transfer_number'] as String?,
        language: j['language'] as String,
        recordingEnabled: j['recording_enabled'] as bool,
        isActive: j['is_active'] as bool,
      );

  final String id;
  final String phoneNumber;
  final String? transferNumber;
  final String language; // en or hi
  final bool recordingEnabled;
  final bool isActive;
}

class VoiceCall {
  const VoiceCall({required this.id, required this.callerNumber, required this.status, required this.startedAt, required this.durationSeconds});

  factory VoiceCall.fromJson(Map<String, dynamic> j) => VoiceCall(
        id: j['id'] as String,
        callerNumber: j['caller_number'] as String,
        status: j['status'] as String,
        startedAt: DateTime.parse(j['started_at'] as String),
        durationSeconds: j['duration_seconds'] as int,
      );

  final String id;
  final String callerNumber;
  final String status; // in_progress, completed, handoff, emergency
  final DateTime startedAt;
  final int durationSeconds;

  String get statusText => switch (status) {
        'in_progress' => 'In progress',
        'completed' => 'Completed',
        'handoff' => 'Passed to front desk',
        'emergency' => 'Emergency script',
        _ => status,
      };

  String get length => '${durationSeconds ~/ 60}:${(durationSeconds % 60).toString().padLeft(2, '0')}';
}

class CallLog {
  const CallLog({required this.calls, required this.minutesThisMonth});

  factory CallLog.fromJson(Map<String, dynamic> j) => CallLog(
        calls: [for (final c in j['calls'] as List) VoiceCall.fromJson(c as Map<String, dynamic>)],
        minutesThisMonth: (j['minutes_this_month'] as num?)?.toInt() ?? 0,
      );

  final List<VoiceCall> calls;
  final int minutesThisMonth;
}

class KnowledgeDoc {
  const KnowledgeDoc({required this.id, required this.title, required this.kind, required this.status, required this.error, required this.chunkCount, required this.content});

  factory KnowledgeDoc.fromJson(Map<String, dynamic> j) => KnowledgeDoc(
        id: j['id'] as String,
        title: j['title'] as String,
        kind: j['kind'] as String,
        status: j['status'] as String,
        error: j['error'] as String?,
        chunkCount: j['chunk_count'] as int? ?? 0,
        content: j['content'] as String? ?? '',
      );

  final String id;
  final String title;
  final String kind; // faq, text or file
  final String status; // processing, ready or failed
  final String? error;
  final int chunkCount;
  final String content;

  String get kindLabel => switch (kind) { 'faq' => 'Question and answer', 'file' => 'File', _ => 'Text' };
}

class SearchHit {
  const SearchHit({required this.title, required this.text});

  factory SearchHit.fromJson(Map<String, dynamic> j) => SearchHit(title: j['title'] as String, text: j['text'] as String);

  final String title;
  final String text;
}

class Member {
  const Member({required this.userId, required this.email, required this.fullName, required this.role});

  factory Member.fromJson(Map<String, dynamic> j) => Member(
        userId: j['user_id'] as String,
        email: j['email'] as String,
        fullName: j['full_name'] as String,
        role: Role.parse(j['role'] as String?) ?? Role.receptionist,
      );

  final String userId;
  final String email;
  final String fullName;
  final Role role;
}

class ClinicLocation {
  const ClinicLocation({required this.id, required this.name, required this.address, required this.timezone});

  factory ClinicLocation.fromJson(Map<String, dynamic> j) =>
      ClinicLocation(id: j['id'] as String, name: j['name'] as String, address: j['address'] as String?, timezone: j['timezone'] as String);

  final String id;
  final String name;
  final String? address;
  final String timezone;
}
