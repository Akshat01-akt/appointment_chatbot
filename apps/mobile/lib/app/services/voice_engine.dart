import 'dart:async';

import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Listening and speaking on the phone itself. The voice conversation talks to this interface, so tests can
/// replace it with a fake and the real one can be swapped without touching the screen.
abstract class VoiceEngine {
  /// Asks for the microphone and checks the phone can recognise speech. False when refused or unsupported.
  Future<bool> init();

  /// Listens for one phrase. [onPartial] gets the words so far; exactly one of [onFinal] or [onNothing] ends it.
  Future<void> listen({
    required String locale,
    required void Function(String text) onPartial,
    required void Function(String text) onFinal,
    required void Function() onNothing,
  });

  Future<void> stopListening();

  /// Completes when the phone has finished speaking [text] (or was stopped).
  Future<void> speak(String text, String locale);

  Future<void> stopSpeaking();
}

class DeviceVoice implements VoiceEngine {
  final _stt = SpeechToText();
  final _tts = FlutterTts();
  var _ready = false;
  var _ttsReady = false;
  void Function()? _onNothing;
  var _done = false;

  @override
  Future<bool> init() async {
    if (_ready) return true;
    _ready = await _stt.initialize(
      onError: (e) {
        // "no match" and "timeout" just mean nobody spoke; other errors also end the turn.
        _finish(() => _onNothing?.call());
      },
    );
    return _ready;
  }

  void _finish(void Function() then) {
    if (_done) return;
    _done = true;
    then();
  }

  @override
  Future<void> listen({
    required String locale,
    required void Function(String text) onPartial,
    required void Function(String text) onFinal,
    required void Function() onNothing,
  }) async {
    _done = false;
    _onNothing = onNothing;
    await _stt.listen(
      listenOptions: SpeechListenOptions(
        localeId: locale.replaceAll('-', '_'),
        listenFor: const Duration(seconds: 30),
        pauseFor: const Duration(seconds: 3),
        partialResults: true,
        cancelOnError: true,
        listenMode: ListenMode.dictation,
      ),
      onResult: (r) {
        if (r.finalResult) {
          final text = r.recognizedWords.trim();
          _finish(() => text.isEmpty ? onNothing() : onFinal(text));
        } else {
          onPartial(r.recognizedWords);
        }
      },
    );
  }

  @override
  Future<void> stopListening() async {
    _done = true; // a stopped turn must not report a result afterwards
    await _stt.cancel();
  }

  @override
  Future<void> speak(String text, String locale) async {
    if (!_ttsReady) {
      await _tts.awaitSpeakCompletion(true);
      await _tts.setSpeechRate(0.5);
      _ttsReady = true;
    }
    await _tts.setLanguage(locale);
    await _tts.speak(text);
  }

  @override
  Future<void> stopSpeaking() async {
    await _tts.stop();
  }
}
