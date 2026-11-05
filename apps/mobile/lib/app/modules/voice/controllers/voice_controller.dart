import 'dart:async';

import 'package:get/get.dart';

import '../../../services/clinic_service.dart';
import '../../../services/voice_engine.dart';
import '../../home/controllers/home_controller.dart';

enum VoiceState { starting, listening, thinking, speaking, paused, unavailable }

/// A spoken conversation with Maya: she speaks, the patient answers, and it repeats until the patient ends it,
/// stays quiet twice, or a team member takes over. It uses the same chat as the typed tab (same thread and the
/// same server-side booking), so what is said here also shows in the chat.
class VoiceController extends GetxController {
  VoiceController({HomeController? chat, VoiceEngine? engine, this.thinkLimit = const Duration(seconds: 60)})
      : _chat = chat ?? Get.find<HomeController>(),
        _engine = engine ?? Get.find<VoiceEngine>();

  final HomeController _chat;
  final VoiceEngine _engine;
  final Duration thinkLimit;

  final state = VoiceState.starting.obs;
  final heard = ''.obs; // what the patient is saying right now
  final said = ''.obs; // Maya's last reply
  final notice = RxnString();
  final locale = 'en-IN'.obs;

  var _session = 0; // bumps whenever the conversation is ended, so late callbacks from the old one are ignored
  var _quiet = 0;

  bool get hindi => locale.value == 'hi-IN';

  @override
  void onReady() {
    super.onReady();
    unawaited(begin());
  }

  @override
  void onClose() {
    _session++;
    unawaited(_engine.stopListening());
    unawaited(_engine.stopSpeaking());
    super.onClose();
  }

  Future<void> begin() async {
    final id = ++_session;
    state.value = VoiceState.starting;
    notice.value = null;
    _quiet = 0;
    final ok = await _engine.init();
    if (id != _session) return;
    if (!ok) {
      state.value = VoiceState.unavailable;
      notice.value = 'Voice needs the microphone and speech recognition. Allow microphone access in Settings, or type to Maya instead.';
      return;
    }
    // A new conversation opens with Maya's greeting; a continued one goes straight to listening.
    if (_chat.lines.isEmpty) {
      await _say(id, _chat.greeting);
    } else {
      await _listen(id);
    }
  }

  Future<void> _say(int id, String text) async {
    if (id != _session) return;
    said.value = text;
    state.value = VoiceState.speaking;
    await _engine.speak(_spoken(text), locale.value);
    if (id != _session) return;
    await _listen(id);
  }

  Future<void> _listen(int id) async {
    if (id != _session) return;
    heard.value = '';
    state.value = VoiceState.listening;
    await _engine.listen(
      locale: locale.value,
      onPartial: (t) {
        if (id == _session) heard.value = t;
      },
      onFinal: (t) {
        if (id == _session) unawaited(_handle(id, t));
      },
      onNothing: () {
        if (id != _session) return;
        _quiet++;
        if (_quiet >= 2) {
          state.value = VoiceState.paused;
          notice.value = "I didn't hear anything. Tap the microphone to talk again.";
        } else {
          unawaited(_listen(id));
        }
      },
    );
  }

  Future<void> _handle(int id, String text) async {
    _quiet = 0;
    heard.value = text;
    state.value = VoiceState.thinking;
    final before = _chat.lines.length;
    await _chat.send(text).timeout(thinkLimit, onTimeout: () {});
    if (id != _session) return;
    final replies = _chat.lines.skip(before).where((l) => l.from != 'me').toList();
    if (replies.isEmpty) {
      // The chat reported a problem (offline, too fast, ...). Say so instead of sitting silent.
      final problem = _chat.problem.value ?? "Sorry, I couldn't answer that.";
      notice.value = problem;
      await _say(id, problem);
      return;
    }
    notice.value = null;
    if (_chat.human.value) {
      // A person has the chat now: stop talking and let them reply in the chat.
      said.value = replies.last.text;
      state.value = VoiceState.paused;
      notice.value = 'A team member has joined. Their reply will appear in the chat.';
      await _engine.speak(_spoken(replies.last.text), locale.value);
      return;
    }
    await _say(id, replies.last.text);
  }

  /// The big button: stops Maya mid-sentence and listens, or starts listening again after a pause.
  Future<void> tapOrb() async {
    switch (state.value) {
      case VoiceState.speaking:
        _session++;
        await _engine.stopSpeaking();
        await _listen(_session);
      case VoiceState.paused:
        final id = ++_session;
        notice.value = null;
        _quiet = 0;
        await _listen(id);
      case VoiceState.listening:
        // Done talking: stop and wait for what was heard to come through as the final words.
        _session++;
        final text = heard.value.trim();
        await _engine.stopListening();
        if (text.isEmpty) {
          state.value = VoiceState.paused;
        } else {
          await _handle(_session, text);
        }
      case VoiceState.unavailable:
        await begin();
      case VoiceState.starting || VoiceState.thinking:
        break;
    }
  }

  Future<void> toggleLanguage() async {
    locale.value = hindi ? 'en-IN' : 'hi-IN';
    final id = ++_session;
    await _engine.stopListening();
    await _engine.stopSpeaking();
    await _listen(id);
  }

  /// Leaves the conversation: stops listening and speaking.
  Future<void> end() async {
    _session++;
    await _engine.stopListening();
    await _engine.stopSpeaking();
    Get.back<void>();
  }

  /// Plain words for the speaker: no markdown marks or links read out.
  static String _spoken(String text) => text.replaceAll(RegExp(r'[*_#`>]'), '').replaceAll(RegExp(r'https?://\S+'), 'the link in the chat').trim();

  String get clinicName => Get.find<ClinicService>().catalog.value?.clinicName ?? 'Maya';
}
