import 'package:ai_receptionist/app/core/clinic_code.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('parseClinicSlug', () {
    test('accepts a bare code and lower-cases it', () {
      expect(parseClinicSlug('Glow-Clinic'), 'glow-clinic');
      expect(parseClinicSlug('  glow  '), 'glow');
    });

    test('reads the slug out of a booking link', () {
      expect(parseClinicSlug('https://app.example.com/book/glow'), 'glow');
      expect(parseClinicSlug('http://10.0.2.2:3000/book/glow-2/appointments'), 'glow-2');
      expect(parseClinicSlug('https://x.io/book/glow?form=1'), 'glow');
    });

    test('rejects empty, spaced or odd input', () {
      expect(parseClinicSlug(''), isNull);
      expect(parseClinicSlug('   '), isNull);
      expect(parseClinicSlug('two words'), isNull);
      expect(parseClinicSlug('-leading'), isNull);
      expect(parseClinicSlug('a/b'), isNull);
      expect(parseClinicSlug('https://example.com/other/path'), isNull);
    });
  });
}
