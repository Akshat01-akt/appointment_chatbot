class StaffNotification {
  const StaffNotification({required this.id, required this.kind, required this.title, required this.body, required this.link, required this.createdAt, required this.read});

  factory StaffNotification.fromJson(Map<String, dynamic> j) => StaffNotification(
        id: j['id'] as String,
        kind: j['kind'] as String? ?? '',
        title: j['title'] as String? ?? '',
        body: j['body'] as String? ?? '',
        link: j['link'] as String? ?? '',
        createdAt: DateTime.parse(j['created_at'] as String),
        read: j['read'] as bool? ?? false,
      );

  final String id;
  final String kind;
  final String title;
  final String body;
  final String link;
  final DateTime createdAt;
  final bool read;
}
