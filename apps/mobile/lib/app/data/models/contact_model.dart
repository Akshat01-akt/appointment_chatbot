class ContactInfo {
  const ContactInfo({required this.name, required this.phone, required this.email, required this.address, required this.hours});

  factory ContactInfo.fromJson(Map<String, dynamic> j) => ContactInfo(
        name: j['name'] as String,
        phone: j['phone'] as String?,
        email: j['email'] as String?,
        address: j['address'] as String?,
        hours: [
          for (final h in j['hours'] as List)
            OpeningHours(
              weekday: (h as Map<String, dynamic>)['weekday'] as int,
              spans: [
                for (final s in h['spans'] as List) '${(s as Map<String, dynamic>)['start']} – ${s['end']}',
              ],
            ),
        ],
      );

  final String name;
  final String? phone;
  final String? email;
  final String? address;
  final List<OpeningHours> hours;
}

class OpeningHours {
  const OpeningHours({required this.weekday, required this.spans});

  final int weekday; // 0 = Monday
  final List<String> spans;
}
