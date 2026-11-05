import 'dart:async';

import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/app/modules/home/controllers/home_controller.dart';
import 'package:ai_receptionist/app/modules/voice/controllers/voice_controller.dart';
import 'package:ai_receptionist/app/modules/voice/views/voice_view.dart';
import 'package:ai_receptionist/app/services/voice_engine.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

/// A phone that hears what the test tells it and records what it was asked to say.
class FakeVoice implements VoiceEngine {
  FakeVoice({this.allowed = true});

  final bool allowed;
  final spoken = <String>[];
  var listening = 0;
  var stopped = 0;
  var speechStopped = 0;
  Completer<void>? holdSpeech; // when set, speak() waits for it
  void Function(String)? _final;
  void Function(String)? _partial;
  void Function()? _nothing;

  @override
  Future<bool> init() async => allowed;

  @override
  Future<void> listen({required String locale, required void Function(String) onPartial, required void Function(String) onFinal, required void Function() onNothing}) async {
    listening++;
    _partial = onPartial;
    _final = onFinal;
    _nothing = onNothing;
  }

  @override
  Future<void> stopListening() async => stopped++;

  @override
  Future<void> speak(String text, String locale) async {
    spoken.add(text);
    await holdSpeech?.future;
  }

  @override
  Future<void> stopSpeaking() async => speechStopped++;

  void hear(String text) => _final!(text);
  void hearPartial(String text) => _partial!(text);
  void hearNothing() => _nothing!();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(initTimeZones);

  Future<(VoiceController, HomeController, FakeVoice)> open({FakeVoice? voice, Reply Function()? chat, Map<String, Object> saved = const {}}) async {
    await startServices((r) {
      if (r.path.endsWith('/chat')) return chat?.call() ?? ok({'reply': 'Dr Shah is free at 4 pm.', 'conversation_token': 't1', 'status': 'ai'});
      if (r.path.endsWith('/widget-config')) return ok({'greeting': 'Hello from Maya'});
      return ok(catalogJson());
    }, saved: saved);
    chooseClinic();
    final fake = voice ?? FakeVoice();
    final home = Get.put(HomeController());
    final c = VoiceController(chat: home, engine: fake);
    Get.put(c);
    await c.begin();
    return (c, home, fake);
  }

  test('a new conversation opens with Maya\'s greeting, then listens', () async {
    final (c, home, voice) = await open();
    expect(voice.spoken, [home.greeting]);
    expect(c.state.value, VoiceState.listening);
    expect(voice.listening, 1);
  });

  test('a continued conversation goes straight to listening', () async {
    final (c, home, voice) = await open();
    await home.send('hi');
    await c.begin();
    expect(voice.spoken, [home.greeting]); // no second greeting
    expect(c.state.value, VoiceState.listening);
  });

  test('what the patient says goes to the chat, Maya\'s reply is spoken, then it listens again', () async {
    final (c, home, voice) = await open();
    voice.hearPartial('I have a ra');
    expect(c.heard.value, 'I have a ra');
    voice.hear('I have a rash');
    await until(() => voice.spoken.length == 2 && voice.listening == 2);
    expect(home.lines.map((l) => (l.from, l.text)), [('me', 'I have a rash'), ('maya', 'Dr Shah is free at 4 pm.')]);
    expect(voice.spoken.last, 'Dr Shah is free at 4 pm.');
    expect(c.said.value, 'Dr Shah is free at 4 pm.');
    expect(c.state.value, VoiceState.listening);
  });

  test('markdown marks and links are not read out', () async {
    final (_, _, voice) = await open(chat: () => ok({'reply': '**Booked** for 4 pm. See https://x.test/a', 'conversation_token': 't1', 'status': 'ai'}));
    voice.hear('book it');
    await until(() => voice.spoken.length == 2);
    expect(voice.spoken.last, 'Booked for 4 pm. See the link in the chat');
  });

  test('a refused microphone says so and offers typing', () async {
    final (c, _, voice) = await open(voice: FakeVoice(allowed: false));
    expect(c.state.value, VoiceState.unavailable);
    expect(c.notice.value, contains('microphone'));
    expect(voice.listening, 0);
  });

  test('one silence listens again; two in a row pause and wait for a tap', () async {
    final (c, _, voice) = await open();
    voice.hearNothing();
    await until(() => voice.listening == 2);
    expect(c.state.value, VoiceState.listening);
    voice.hearNothing();
    await until(() => c.state.value == VoiceState.paused);
    expect(c.notice.value, contains("didn't hear"));
    await c.tapOrb();
    expect(c.state.value, VoiceState.listening);
    expect(c.notice.value, isNull);
  });

  test('tapping while Maya speaks stops her and listens', () async {
    final voice = FakeVoice()..holdSpeech = Completer<void>();
    final (c, _, _) = (await (() async {
      await startServices((r) => r.path.endsWith('/widget-config') ? ok({'greeting': 'Hello'}) : ok(catalogJson()));
      chooseClinic();
      final home = Get.put(HomeController());
      final ctl = VoiceController(chat: home, engine: voice);
      Get.put(ctl);
      unawaited(ctl.begin());
      await until(() => voice.spoken.isNotEmpty);
      return (ctl, home, voice);
    })());
    expect(c.state.value, VoiceState.speaking);
    await c.tapOrb();
    expect(voice.speechStopped, 1);
    expect(c.state.value, VoiceState.listening);
    voice.holdSpeech!.complete(); // the old speech finishing late must not start a second listen
    await Future<void>.delayed(const Duration(milliseconds: 20));
    expect(voice.listening, 1);
  });

  test('a chat problem is spoken instead of leaving silence', () async {
    final (c, _, voice) = await open(chat: () => apiFail(429, 'rate_limited', 'slow'));
    voice.hear('hello');
    await until(() => voice.spoken.length == 2);
    expect(voice.spoken.last, contains('too quickly'));
    expect(c.notice.value, contains('too quickly'));
  });

  test('when a team member takes over, the voice conversation stops listening', () async {
    final (c, _, voice) = await open(chat: () => ok({'reply': 'A team member will reply.', 'conversation_token': 't1', 'status': 'human'}));
    voice.hear('I want a person');
    await until(() => c.state.value == VoiceState.paused);
    expect(c.notice.value, contains('team member'));
    expect(voice.listening, 1); // not listening again
  });

  test('a late answer after ending is ignored', () async {
    final (c, _, voice) = await open();
    voice.hear('hello');
    c.onClose();
    await Future<void>.delayed(const Duration(milliseconds: 50));
    expect(voice.listening, 1);
  });

  testWidgets('the screen shows what Maya is doing and the controls', (tester) async {
    await startServices((r) => r.path.endsWith('/widget-config') ? ok({'greeting': 'Hello'}) : ok(catalogJson()));
    chooseClinic();
    final voice = FakeVoice();
    final home = Get.put(HomeController());
    Get.put(VoiceController(chat: home, engine: voice));
    await tester.pumpWidget(testApp(home: const VoiceView()));
    await tester.runAsync(() => until(() => voice.listening == 1));
    await tester.pump();
    expect(find.byKey(const Key('voice-status')), findsOneWidget);
    expect(find.text("I'm listening. Tap when you're done."), findsOneWidget);
    expect(find.byKey(const Key('voice-end')), findsOneWidget);
    expect(find.byKey(const Key('voice-language')), findsOneWidget);
    voice.hearPartial('I need a check-up');
    await tester.pump();
    expect(find.text('I need a check-up'), findsOneWidget);
  });
}
