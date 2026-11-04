import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/data/models/workspace_models.dart';
import 'package:ai_receptionist/staff/modules/calls/controllers/calls_controller.dart';
import 'package:ai_receptionist/staff/modules/inbox/controllers/conversation_controller.dart';
import 'package:ai_receptionist/staff/modules/inbox/controllers/inbox_controller.dart';
import 'package:ai_receptionist/staff/modules/knowledge/controllers/knowledge_controller.dart';
import 'package:ai_receptionist/staff/modules/receptionist/controllers/receptionist_controller.dart';
import 'package:ai_receptionist/staff/modules/settings/controllers/settings_controller.dart';
import 'package:ai_receptionist/staff/modules/shell/controllers/shell_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

Map<String, dynamic> conversationJson({String id = 'c1', String status = 'human', String? name = 'Priya Shah'}) => {
      'id': id,
      'channel': 'web',
      'status': status,
      'customer_name': name,
      'customer_email': 'p@x.test',
      'handoff_reason': 'Asked about a refund',
      'last_message_at': DateTime.now().toUtc().toIso8601String(),
      'preview': 'I need a refund',
    };

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(initTimeZones);

  group('inbox', () {
    test('opens on the chats that need a person', () async {
      final clinic = FakeClinic()..on('GET /conversations', (_) => ok([conversationJson()]));
      await startStaff(clinic);
      final c = Get.put(InboxController());
      await until(() => c.items.isNotEmpty);
      expect(c.filter.value, ConversationStatus.human);
      expect(clinic.sent('GET /conversations').first.queryParameters['status_filter'], 'human');
      expect(c.items.single.who, 'Priya Shah');
    });

    test('the All filter asks for no status', () async {
      final clinic = FakeClinic()..on('GET /conversations', (_) => ok(<Object>[]));
      await startStaff(clinic);
      final c = Get.put(InboxController());
      await until(() => !c.loading.value);
      await c.setFilter(null);
      expect(clinic.sent('GET /conversations').last.queryParameters.containsKey('status_filter'), isFalse);
    });

    test('a visitor without a name is shown as a website visitor', () async {
      final clinic = FakeClinic()..on('GET /conversations', (_) => ok([conversationJson(name: null)]));
      await startStaff(clinic);
      final c = Get.put(InboxController());
      await until(() => c.items.isNotEmpty);
      expect(c.items.single.who, 'Website visitor');
    });

    test('the empty text depends on the filter', () async {
      await startStaff(FakeClinic());
      final c = Get.put(InboxController());
      expect(c.emptyText, 'Nothing is waiting for you.');
      c.filter.value = ConversationStatus.resolved;
      expect(c.emptyText, contains('No conversations here yet'));
    });

    test('an error is shown, and the list keeps working after', () async {
      var fail = true;
      final clinic = FakeClinic()..on('GET /conversations', (_) => fail ? apiFail(500, 'boom', 'Server trouble.') : ok([conversationJson()]));
      await startStaff(clinic);
      final c = Get.put(InboxController());
      await until(() => !c.loading.value);
      expect(c.error.value, 'Server trouble.');
      fail = false;
      await c.load();
      expect(c.items, hasLength(1));
      expect(c.error.value, isNull);
    });

    test('the waiting badge counts chats that need a person and survives a refusal', () async {
      final clinic = FakeClinic()..on('GET /conversations/needs-attention', (_) => ok({'count': 3}));
      await startStaff(clinic);
      final shell = Get.put(ShellController());
      await until(() => shell.waiting.value == 3);
      expect(shell.waiting.value, 3);
      clinic.on('GET /conversations/needs-attention', (_) => apiFail(403, 'forbidden', 'No.'));
      await shell.refreshWaiting();
      expect(shell.waiting.value, 3); // quietly keeps the last number
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });
  });

  group('one conversation', () {
    final summary = ConversationSummary.fromJson(conversationJson());

    Future<ConversationController> open(FakeClinic clinic) async {
      await startStaff(clinic);
      final c = Get.put(ConversationController(summary));
      await until(() => c.detail.value != null);
      return c;
    }

    FakeClinic withMessages() => FakeClinic()
      ..on('GET /conversations/c1', (_) => ok({
            ...conversationJson(),
            'messages': [
              {'id': 'm1', 'role': 'customer', 'content': 'I need a refund', 'created_at': DateTime.now().toUtc().toIso8601String()},
              {'id': 'm2', 'role': 'assistant', 'content': 'Let me get a person.', 'created_at': DateTime.now().toUtc().toIso8601String()},
            ],
          }));

    test('loads the messages in order', () async {
      final c = await open(withMessages());
      expect(c.detail.value!.messages.map((m) => m.role), ['customer', 'assistant']);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('a reply is sent trimmed and the box is cleared', () async {
      final clinic = withMessages();
      final c = await open(clinic);
      c.reply.text = '  Happy to help.  ';
      await c.send();
      expect(clinic.lastBody('POST /conversations/c1/messages'), {'content': 'Happy to help.'});
      expect(c.reply.text, isEmpty);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('an empty reply is not sent', () async {
      final clinic = withMessages();
      final c = await open(clinic);
      c.reply.text = '   ';
      await c.send();
      expect(clinic.sent('POST /conversations/c1/messages'), isEmpty);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('a refused reply keeps the text and shows why', () async {
      final clinic = withMessages()..on('POST /conversations/c1/messages', (_) => apiFail(403, 'forbidden', 'Your role cannot reply.'));
      final c = await open(clinic);
      c.reply.text = 'Hello';
      await c.send();
      expect(c.error.value, 'Your role cannot reply.');
      expect(c.reply.text, 'Hello');
      expect(c.sending.value, isFalse);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('resolve and hand back call their endpoints', () async {
      final clinic = withMessages();
      final c = await open(clinic);
      await c.resolve();
      await c.handBack();
      expect(clinic.sent('POST /conversations/c1/resolve'), hasLength(1));
      expect(clinic.sent('POST /conversations/c1/return-to-assistant'), hasLength(1));
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('who may reply follows the role', () async {
      await startStaff(withMessages());
      expect(Get.put(ConversationController(summary)).canReply, isTrue);
      Get.reset();
      await startStaff(FakeClinic(role: Role.branchAdmin)..on('GET /conversations/c1', (_) => ok({...conversationJson(), 'messages': <Object>[]})));
      expect(Get.put(ConversationController(summary)).canReply, isTrue);
      Get.reset();
    });
  });

  group('calls', () {
    FakeClinic phones() => FakeClinic()
      ..on('GET /voice/lines', (_) => ok([
            {'id': 'l1', 'phone_number': '+918012345678', 'transfer_number': null, 'location_id': null, 'language': 'en', 'recording_enabled': false, 'is_active': true},
          ]))
      ..on('GET /voice/calls', (_) => ok({
            'minutes_this_month': 12,
            'calls': [
              {'id': 'k1', 'conversation_id': 'c1', 'caller_number': '+919876545678', 'status': 'emergency', 'started_at': DateTime.now().toUtc().toIso8601String(), 'duration_seconds': 42},
            ],
          }));

    test('loads the lines and the log', () async {
      await startStaff(phones());
      final c = Get.put(CallsController());
      await until(() => c.log.value != null);
      expect(c.lines.single.phoneNumber, '+918012345678');
      expect(c.log.value!.calls.single.statusText, 'Emergency script');
      expect(c.log.value!.calls.single.length, '0:42');
      expect(c.log.value!.minutesThisMonth, 12);
    });

    test('a number is required to add a line', () async {
      final clinic = phones();
      await startStaff(clinic);
      final c = Get.put(CallsController());
      await until(() => c.log.value != null);
      await c.addLine();
      expect(c.error.value, contains('Enter the clinic phone number'));
      expect(clinic.sent('POST /voice/lines'), isEmpty);
    });

    test('adding a line sends the number, front desk and language', () async {
      final clinic = phones();
      await startStaff(clinic);
      final c = Get.put(CallsController());
      await until(() => c.log.value != null);
      c.phone.text = ' +918011112222 ';
      c.transfer.text = '+918099999999';
      c.language.value = 'hi';
      await c.addLine();
      expect(clinic.lastBody('POST /voice/lines'), {'phone_number': '+918011112222', 'transfer_number': '+918099999999', 'language': 'hi'});
    });

    test('language, recording and pause each send only their own change', () async {
      final clinic = phones();
      await startStaff(clinic);
      final c = Get.put(CallsController());
      await until(() => c.log.value != null);
      final line = c.lines.first;
      await c.setLanguage(line, 'hi');
      await c.setRecording(line, true);
      await c.toggleActive(line);
      final bodies = clinic.sent('PATCH /voice/lines/l1').map((r) => r.data).toList();
      expect(bodies, [
        {'language': 'hi'},
        {'recording_enabled': true},
        {'is_active': false},
      ]);
    });

    test('a transcript loads once, the first time a call is opened', () async {
      final clinic = phones()
        ..on('GET /voice/calls/k1', (_) => ok({
              'id': 'k1',
              'messages': [
                {'id': 'm1', 'role': 'customer', 'content': 'Help'},
              ],
            }));
      await startStaff(clinic);
      final c = Get.put(CallsController());
      await until(() => c.log.value != null);
      final call = c.log.value!.calls.first;
      await c.loadTranscript(call);
      await c.loadTranscript(call);
      expect(c.transcripts['k1']!.single.content, 'Help');
      expect(clinic.sent('GET /voice/calls/k1'), hasLength(1));
    });

    test('only roles that may change the organization can change phone lines', () async {
      await startStaff(FakeClinic(role: Role.receptionist));
      expect(Get.put(CallsController()).canEdit, isFalse);
    });
  });

  group('knowledge', () {
    test('who may edit follows the knowledge permission', () async {
      await startStaff(FakeClinic(role: Role.branchAdmin));
      expect(Get.put(KnowledgeController()).canEdit, isTrue);
      await startStaff(FakeClinic(role: Role.receptionist));
      expect(Get.put(KnowledgeController()).canEdit, isFalse);
    });

    test('a question and answer are both required', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      expect(await c.addFaq('When are you open?', '  '), isFalse);
      expect(c.error.value, 'Write both the question and the answer.');
      expect(clinic.sent('POST /knowledge/documents'), isEmpty);
    });

    test('a question and answer are sent as an FAQ', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      expect(await c.addFaq(' When are you open? ', ' 9 to 6. '), isTrue);
      expect(clinic.lastBody('POST /knowledge/documents'), {'kind': 'faq', 'question': 'When are you open?', 'answer': '9 to 6.'});
    });

    test('text needs a title and some text', () async {
      await startStaff(FakeClinic());
      final c = Get.put(KnowledgeController());
      expect(await c.addText('', 'x'), isFalse);
      expect(await c.addText('Refunds', ''), isFalse);
    });

    test('a failed add keeps the sheet open (returns false) and shows why', () async {
      final clinic = FakeClinic()..on('POST /knowledge/documents', (_) => apiFail(403, 'forbidden', 'Not allowed.'));
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      expect(await c.addFaq('Q', 'A'), isFalse);
      expect(c.error.value, 'Not allowed.');
    });

    test('editing saves the new content and closes the editor', () async {
      final clinic = FakeClinic()
        ..on('GET /knowledge/documents', (_) => ok([
              {'id': 'd1', 'title': 'Hours', 'kind': 'faq', 'source_name': null, 'status': 'ready', 'error': null, 'chunk_count': 1, 'content': 'old'},
            ]));
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      await until(() => c.docs.isNotEmpty);
      c.startEdit(c.docs.first);
      expect(c.editText.text, 'old');
      c.editText.text = 'new';
      await c.saveEdit(c.docs.first);
      expect(clinic.lastBody('PATCH /knowledge/documents/d1'), {'content': 'new'});
      expect(c.editingId.value, isNull);
    });

    test('a failed edit keeps the editor open', () async {
      final clinic = FakeClinic()
        ..on('GET /knowledge/documents', (_) => ok([
              {'id': 'd1', 'title': 'Hours', 'kind': 'faq', 'source_name': null, 'status': 'ready', 'error': null, 'chunk_count': 1, 'content': 'old'},
            ]))
        ..on('PATCH /knowledge/documents/d1', (_) => apiFail(422, 'invalid', 'Too long.'));
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      await until(() => c.docs.isNotEmpty);
      c.startEdit(c.docs.first);
      await c.saveEdit(c.docs.first);
      expect(c.editingId.value, 'd1');
      expect(c.error.value, 'Too long.');
    });

    test('searching shows hits, and none is a valid answer', () async {
      final clinic = FakeClinic()..on('POST /knowledge/search', (_) => ok([{'document_id': 'd1', 'title': 'Hours', 'text': '9 to 6', 'score': 0.9}]));
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      c.query.text = 'hours';
      await c.search();
      expect(c.hits.value!.single.title, 'Hours');
      clinic.on('POST /knowledge/search', (_) => ok(<Object>[]));
      await c.search();
      expect(c.hits.value, isEmpty);
    });

    test('an empty search does nothing', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(KnowledgeController());
      c.query.text = '  ';
      await c.search();
      expect(clinic.sent('POST /knowledge/search'), isEmpty);
    });
  });

  group('receptionist', () {
    test('loads its settings and the clinic code', () async {
      await startStaff(FakeClinic());
      final c = Get.put(ReceptionistController());
      await until(() => c.config.value != null && c.slug.value.isNotEmpty);
      expect(c.name.text, 'Maya');
      expect(c.slug.value, 'glow');
      expect(c.statusText(c.config.value!), 'Published. Customers can chat with it.');
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('only owners and admins can change it', () async {
      await startStaff(FakeClinic(role: Role.branchAdmin));
      expect(Get.put(ReceptionistController()).canEdit, isFalse);
      await startStaff(FakeClinic(role: Role.clinicAdmin));
      expect(Get.put(ReceptionistController()).canEdit, isTrue);
    });

    test('name, greeting and fallback are required', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(ReceptionistController());
      await until(() => c.config.value != null);
      c.greeting.text = '';
      await c.save();
      expect(c.error.value, contains('Fill in the name'));
      expect(clinic.sent('PUT /receptionist'), isEmpty);
    });

    test('saving sends every field, with an empty hand-over note as null', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(ReceptionistController());
      await until(() => c.config.value != null);
      c.tone.value = 'professional';
      c.greeting.text = '  Welcome!  ';
      await c.save();
      expect(clinic.lastBody('PUT /receptionist'), {
        'name': 'Maya',
        'greeting': 'Welcome!',
        'tone': 'professional',
        'language': 'en',
        'fallback_message': 'Let me get a person.',
        'handoff_instructions': null,
      });
      expect(c.saved.value, isTrue);
    });

    test('publish and pause call their endpoints', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(ReceptionistController());
      await until(() => c.config.value != null);
      await c.setPublished(false);
      await c.setPublished(true);
      expect(clinic.sent('POST /receptionist/pause'), hasLength(1));
      expect(clinic.sent('POST /receptionist/publish'), hasLength(1));
    });

    test('the preview chat keeps one conversation and shows a failure as a reply', () async {
      final clinic = FakeClinic()
        ..on('POST /receptionist/preview', (r) => ok({'reply': 'We have 4 pm.', 'conversation_id': 'cv1', 'status': 'ai', 'tool_trace': <Object>[]}));
      await startStaff(clinic);
      final c = Get.put(ReceptionistController());
      c.previewInput.text = 'Can I book?';
      await c.sendPreview();
      c.previewInput.text = 'At 4?';
      await c.sendPreview();
      expect(clinic.sent('POST /receptionist/preview').last.data['conversation_id'], 'cv1');
      expect(c.preview.map((l) => l.text), ['Can I book?', 'We have 4 pm.', 'At 4?', 'We have 4 pm.']);
      clinic.on('POST /receptionist/preview', (_) => apiFail(500, 'boom', 'Preview failed.'));
      c.previewInput.text = 'Again';
      await c.sendPreview();
      expect(c.preview.last.text, 'Preview failed.');
      expect(c.previewBusy.value, isFalse);
      c.restartPreview();
      expect(c.preview, isEmpty);
    });
  });

  group('settings', () {
    test('what each role sees and may do', () async {
      await startStaff(FakeClinic());
      var c = Get.put(SettingsController());
      expect((c.canEditBusiness, c.canSeeTeam, c.canInvite, c.canEditLocations), (true, true, true, true));
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does

      await startStaff(FakeClinic(role: Role.branchAdmin));
      c = Get.put(SettingsController());
      expect((c.canEditBusiness, c.canSeeTeam, c.canInvite, c.canEditLocations), (false, true, true, false));
      expect(c.inviteRoles, [Role.doctor, Role.receptionist]);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does

      await startStaff(FakeClinic(role: Role.receptionist));
      c = Get.put(SettingsController());
      expect((c.canEditBusiness, c.canSeeTeam, c.canInvite, c.canEditLocations), (false, false, false, false));
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('roles that cannot see the team never ask for it', () async {
      final clinic = FakeClinic(role: Role.doctor);
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      expect(clinic.sent('GET /organizations/me/members'), isEmpty);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('business: the name and the time zone are checked before saving', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      c.bizName.text = 'G';
      await c.saveBusiness();
      expect(c.error.value, 'Enter the business name.');
      c.bizName.text = 'Glow Clinic';
      c.bizZone.text = 'Mars/Base';
      await c.saveBusiness();
      expect(c.error.value, contains('time zone'));
      expect(clinic.sent('PATCH /organizations/me'), isEmpty);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('business: saving sends the details and reloads who is signed in', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      c.bizName.text = 'Glow Dental';
      c.bizIndustry.text = '';
      await c.saveBusiness();
      expect(clinic.lastBody('PATCH /organizations/me'), {'name': 'Glow Dental', 'timezone': 'Asia/Kolkata', 'industry': null});
      expect(c.notice.value, 'Changes saved.');
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('invite: needs a valid email and sends the chosen role', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      c.inviteEmail.text = 'nope';
      await c.sendInvite();
      expect(clinic.sent('POST /organizations/me/invitations'), isEmpty);
      c.inviteEmail.text = 'new@clinic.test';
      c.inviteRole.value = Role.doctor;
      await c.sendInvite();
      expect(clinic.lastBody('POST /organizations/me/invitations'), {'email': 'new@clinic.test', 'role': 'doctor'});
      expect(c.inviteEmail.text, isEmpty);
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('invite: a refusal from the server is shown', () async {
      final clinic = FakeClinic()..on('POST /organizations/me/invitations', (_) => apiFail(403, 'forbidden', 'You cannot invite that role.'));
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      c.inviteEmail.text = 'new@clinic.test';
      await c.sendInvite();
      expect(c.error.value, 'You cannot invite that role.');
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('a branch admin starts with an invite role they are allowed to give', () async {
      await startStaff(FakeClinic(role: Role.branchAdmin));
      final c = Get.put(SettingsController());
      expect(c.inviteRole.value, isIn([Role.doctor, Role.receptionist]));
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('roles can be changed only for others, and only within what the actor may assign', () async {
      final clinic = FakeClinic(role: Role.branchAdmin)
        ..on('GET /organizations/me/members', (_) => ok([
              {'user_id': 'u1', 'email': 'asha@clinic.test', 'full_name': 'Asha', 'role': 'branch_admin'},
              {'user_id': 'u2', 'email': 'r@x.test', 'full_name': 'Ravi', 'role': 'receptionist'},
              {'user_id': 'u3', 'email': 'o@x.test', 'full_name': 'Owner', 'role': 'owner'},
            ]));
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => c.members.isNotEmpty);
      final byName = {for (final m in c.members) m.fullName: m};
      expect(c.canChangeRole(byName['Asha']!), isFalse); // yourself
      expect(c.canChangeRole(byName['Ravi']!), isTrue);
      expect(c.canChangeRole(byName['Owner']!), isFalse); // above the actor
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });

    test('a location needs a name and is created in the clinic time zone', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(SettingsController());
      await until(() => !c.loading.value);
      await c.addLocation();
      expect(c.error.value, 'Enter a name for the location.');
      c.locName.text = 'Second branch';
      c.locAddress.text = '';
      await c.addLocation();
      expect(clinic.lastBody('POST /locations'), {'name': 'Second branch', 'address': null, 'timezone': 'Asia/Kolkata'});
      Get.deleteAll(force: true); // disposes the controller the way leaving the screen does
    });
  });

  group('leaving a screen before its data arrives', () {
    test('settings: no crash when the screen is closed mid-load', () async {
      await startStaff(FakeClinic());
      Get.put(SettingsController());
      Get.delete<SettingsController>(); // the person went back at once
      await Future<void>.delayed(const Duration(milliseconds: 100)); // the answers arrive after the screen is gone
    });

    test('receptionist: no crash when the screen is closed mid-load', () async {
      await startStaff(FakeClinic());
      Get.put(ReceptionistController());
      Get.delete<ReceptionistController>();
      await Future<void>.delayed(const Duration(milliseconds: 100));
    });
  });
}
