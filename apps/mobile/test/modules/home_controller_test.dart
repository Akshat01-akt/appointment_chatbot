import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/app/modules/home/controllers/home_controller.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(initTimeZones);

  Future<FakeAdapter> start({Reply Function(String path)? chat, Map<String, Object> saved = const {}}) async {
    final adapter = await startServices((r) {
      if (r.path.endsWith('/chat')) return chat?.call(r.path) ?? ok({'reply': 'We have 4 pm free.', 'conversation_token': 't1', 'status': 'ai'});
      if (r.path.endsWith('/widget-config')) return ok({'greeting': 'Hello from Maya'});
      return ok(catalogJson());
    }, saved: saved);
    chooseClinic();
    return adapter;
  }

  test('sending a message shows it, then Maya\'s reply, and remembers the thread', () async {
    await start();
    final c = Get.put(HomeController());
    await c.send('I have a rash');
    expect(c.lines.map((l) => (l.from, l.text)), [('me', 'I have a rash'), ('maya', 'We have 4 pm free.')]);
    expect(c.token.value, 't1');
    expect(c.busy.value, isFalse);
    expect(Get.find<StorageService>().read('chat_glow'), contains('We have 4 pm free.'));
  });

  test('the second message carries the conversation token', () async {
    final adapter = await start();
    final c = Get.put(HomeController());
    await c.send('hello');
    await c.send('again');
    final chats = adapter.requests.where((r) => r.path.endsWith('/chat')).toList();
    expect((chats[0].data as Map).containsKey('conversation_token'), isFalse);
    expect((chats[1].data as Map)['conversation_token'], 't1');
  });

  test('blank messages are ignored', () async {
    final adapter = await start();
    final c = Get.put(HomeController());
    await c.send('   ');
    expect(c.lines, isEmpty);
    expect(adapter.requests.where((r) => r.path.endsWith('/chat')), isEmpty);
  });

  test('a rate limit explains itself and keeps the patient\'s message', () async {
    await start(chat: (_) => apiFail(429, 'rate_limited', 'slow'));
    final c = Get.put(HomeController());
    await c.send('hi');
    expect(c.problem.value, contains('too quickly'));
    expect(c.lines.single.from, 'me');
    expect(c.busy.value, isFalse);
  });

  test('a server failure points the patient to the Contact tab', () async {
    await start(chat: (_) => apiFail(500, 'boom', 'x'));
    final c = Get.put(HomeController());
    await c.send('hi');
    expect(c.problem.value, contains('Contact'));
  });

  test('a handed-over chat is marked as with a team member', () async {
    await start(chat: (_) => ok({'reply': '', 'conversation_token': 't9', 'status': 'human'}));
    final c = Get.put(HomeController());
    await c.send('I need a person');
    expect(c.human.value, isTrue);
    expect(c.lines.map((l) => l.from), ['me']); // no empty reply bubble
    c.onClose(); // stops the polling timer
  });

  test('a saved chat is restored on the next start', () async {
    await start(saved: {
      'chat_glow': '{"token":"t5","human":false,"lines":[{"id":"1","from":"me","text":"hi"},{"id":"2","from":"maya","text":"hello"}]}',
    });
    final c = Get.put(HomeController());
    expect(c.token.value, 't5');
    expect(c.lines.map((l) => l.text), ['hi', 'hello']);
  });

  test('a damaged save is forgotten instead of crashing', () async {
    await start(saved: {'chat_glow': 'not json'});
    final c = Get.put(HomeController());
    expect(c.lines, isEmpty);
  });

  test('start over clears the thread and the saved copy', () async {
    await start();
    final c = Get.put(HomeController());
    await c.send('hi');
    c.startOver();
    expect(c.lines, isEmpty);
    expect(c.token.value, isNull);
    expect(Get.find<StorageService>().read('chat_glow'), isNull);
  });

  test('the greeting comes from the clinic', () async {
    await start();
    await Get.find<ClinicService>().loadCatalog();
    await until(() => Get.find<ClinicService>().greeting.value == 'Hello from Maya'); // arrives a moment after the catalog
    expect(Get.put(HomeController()).greeting, 'Hello from Maya');
  });
}
