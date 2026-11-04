import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/modules/more/views/more_view.dart';
import 'package:ai_receptionist/staff/modules/shell/controllers/shell_controller.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('what each role may change (mirrors the backend permission map)', () {
    test('owner and clinic admin may change everything', () {
      for (final role in [Role.owner, Role.clinicAdmin]) {
        for (final area in Area.values) {
          expect(canWrite(role, area), isTrue, reason: '$role $area');
        }
      }
    });

    test('branch admin: staff, appointments, knowledge, conversations and invitations, but not services, receptionist or business', () {
      const r = Role.branchAdmin;
      expect(canWrite(r, Area.staff), isTrue);
      expect(canWrite(r, Area.appointments), isTrue);
      expect(canWrite(r, Area.knowledge), isTrue);
      expect(canWrite(r, Area.conversations), isTrue);
      expect(canWrite(r, Area.members), isTrue);
      expect(canWrite(r, Area.services), isFalse);
      expect(canWrite(r, Area.receptionist), isFalse);
      expect(canWrite(r, Area.organization), isFalse);
      expect(canWrite(r, Area.locations), isFalse);
    });

    test('doctor: appointments only', () {
      for (final area in Area.values) {
        expect(canWrite(Role.doctor, area), area == Area.appointments, reason: '$area');
      }
    });

    test('receptionist: appointments and conversations only', () {
      for (final area in Area.values) {
        expect(canWrite(Role.receptionist, area), area == Area.appointments || area == Area.conversations, reason: '$area');
      }
    });

    test('nobody (no role) may change anything', () {
      for (final area in Area.values) {
        expect(canWrite(null, area), isFalse);
      }
    });
  });

  group('what each role may read', () {
    test('doctors cannot read conversations, knowledge, the receptionist or the team', () {
      for (final p in [Permission.conversationsRead, Permission.knowledgeRead, Permission.receptionistRead, Permission.membersRead]) {
        expect(hasPermission(Role.doctor, p), isFalse, reason: '$p');
      }
    });

    test('receptionists read conversations but not knowledge, the receptionist or the team', () {
      expect(hasPermission(Role.receptionist, Permission.conversationsRead), isTrue);
      expect(hasPermission(Role.receptionist, Permission.knowledgeRead), isFalse);
      expect(hasPermission(Role.receptionist, Permission.receptionistRead), isFalse);
      expect(hasPermission(Role.receptionist, Permission.membersRead), isFalse);
    });

    test('branch admins read the receptionist but cannot write it', () {
      expect(hasPermission(Role.branchAdmin, Permission.receptionistRead), isTrue);
      expect(hasPermission(Role.branchAdmin, Permission.receptionistWrite), isFalse);
    });

    test('every role may read the business, services, staff, locations and appointments', () {
      for (final role in Role.values) {
        for (final p in [Permission.organizationRead, Permission.servicesRead, Permission.staffRead, Permission.locationsRead, Permission.appointmentsRead]) {
          expect(hasPermission(role, p), isTrue, reason: '$role $p');
        }
      }
    });
  });

  group('who may hand out which role', () {
    test('owner may assign anyone', () => expect(Role.values.every((r) => canAssign(Role.owner, r)), isTrue));

    test('clinic admin may assign everyone but an owner', () {
      expect(canAssign(Role.clinicAdmin, Role.owner), isFalse);
      expect(canAssign(Role.clinicAdmin, Role.clinicAdmin), isTrue);
      expect(canAssign(Role.clinicAdmin, Role.branchAdmin), isTrue);
    });

    test('branch admin may assign only doctors and receptionists', () {
      expect(assignableRoles(Role.branchAdmin), [Role.doctor, Role.receptionist]);
    });

    test('doctors and receptionists may assign nobody', () {
      expect(assignableRoles(Role.doctor), isEmpty);
      expect(assignableRoles(Role.receptionist), isEmpty);
      expect(assignableRoles(null), isEmpty);
    });
  });

  group('navigation follows what a role may read', () {
    test('doctors get no Inbox tab', () {
      expect(tabsFor(Role.doctor), [ShellTab.overview, ShellTab.calendar, ShellTab.more]);
    });

    test('everyone who reads conversations gets the Inbox tab', () {
      for (final role in [Role.owner, Role.clinicAdmin, Role.branchAdmin, Role.receptionist]) {
        expect(tabsFor(role), contains(ShellTab.inbox), reason: '$role');
      }
    });

    List<String> menu(Role role) => [for (final e in entriesFor(role)) e.label];

    test('owner sees every More entry', () {
      expect(menu(Role.owner), ['Calls', 'Services', 'Staff', 'Receptionist', 'Knowledge', 'Settings']);
    });

    test('doctor sees only services, staff and settings', () {
      expect(menu(Role.doctor), ['Services', 'Staff', 'Settings']);
    });

    test('receptionist sees calls, services, staff and settings, not knowledge or the receptionist', () {
      expect(menu(Role.receptionist), ['Calls', 'Services', 'Staff', 'Settings']);
    });

    test('branch admin also sees the receptionist and knowledge', () {
      expect(menu(Role.branchAdmin), containsAll(['Receptionist', 'Knowledge']));
    });
  });

  test('role parsing keeps the API names and rejects unknown ones', () {
    expect(Role.parse('clinic_admin'), Role.clinicAdmin);
    expect(Role.parse('branch_admin'), Role.branchAdmin);
    expect(Role.parse('superuser'), isNull);
    expect(Role.parse(null), isNull);
  });
}
