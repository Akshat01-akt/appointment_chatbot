enum ChatStatus { ai, human, resolved }

ChatStatus chatStatusFrom(String s) => switch (s) {
      'human' => ChatStatus.human,
      'resolved' => ChatStatus.resolved,
      _ => ChatStatus.ai,
    };

class ChatReply {
  const ChatReply({required this.reply, required this.token, required this.status});

  factory ChatReply.fromJson(Map<String, dynamic> j) => ChatReply(
        reply: (j['reply'] as String?) ?? '',
        token: j['conversation_token'] as String,
        status: chatStatusFrom(j['status'] as String),
      );

  final String reply;
  final String token;
  final ChatStatus status;
}

class ChatLine {
  const ChatLine({required this.id, required this.from, required this.text});

  /// `me`, `maya` or `team`.
  final String id;
  final String from;
  final String text;
}

class HistoryMessage {
  const HistoryMessage({required this.id, required this.role, required this.content});

  factory HistoryMessage.fromJson(Map<String, dynamic> j) =>
      HistoryMessage(id: j['id'] as String, role: j['role'] as String, content: j['content'] as String);

  final String id;
  final String role;
  final String content;

  ChatLine toLine() => ChatLine(
        id: id,
        from: switch (role) {
          'customer' => 'me',
          'staff' => 'team',
          _ => 'maya',
        },
        text: content,
      );
}
