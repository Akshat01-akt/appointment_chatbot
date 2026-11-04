import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/api.dart';
import '../../../data/models/chat_model.dart';
import '../../../services/clinic_service.dart';
import '../../../services/session_service.dart';
import '../../../services/storage_service.dart';

/// The chat with Maya. The thread is saved on the phone per clinic so it survives a restart.
class HomeController extends GetxController {
  final lines = <ChatLine>[].obs;
  final token = RxnString();
  final human = false.obs;
  final busy = false.obs;
  final problem = RxnString();

  final input = TextEditingController();
  final scroll = ScrollController();

  final _clinic = Get.find<ClinicService>();
  final _storage = Get.find<StorageService>();
  final _session = Get.find<SessionService>();
  Timer? _poll;
  var _counter = 0;

  String get _key => 'chat_${_clinic.slug.value}';
  String get greeting => _clinic.greeting.value;

  @override
  void onInit() {
    super.onInit();
    _restore();
    ever(lines, (_) => _toBottom());
    ever(busy, (_) => _toBottom());
  }

  @override
  void onClose() {
    _poll?.cancel();
    input.dispose();
    scroll.dispose();
    super.onClose();
  }

  void _restore() {
    final raw = _storage.read(_key);
    if (raw == null) return;
    try {
      final j = jsonDecode(raw) as Map<String, dynamic>;
      token.value = j['token'] as String?;
      human.value = j['human'] as bool? ?? false;
      lines.assignAll([
        for (final l in j['lines'] as List) ChatLine(id: (l as Map<String, dynamic>)['id'] as String, from: l['from'] as String, text: l['text'] as String),
      ]);
      if (human.value) _startPolling();
    } catch (_) {
      // A damaged save is simply forgotten.
    }
  }

  Future<void> _save() => _storage.write(
        _key,
        jsonEncode({
          'token': token.value,
          'human': human.value,
          'lines': [for (final l in lines) {'id': l.id, 'from': l.from, 'text': l.text}],
        }),
      );

  String _id() => 'l${DateTime.now().microsecondsSinceEpoch}-${_counter++}';

  void sendInput() {
    final text = input.text;
    if (text.trim().isEmpty) return;
    input.clear();
    send(text);
  }

  Future<void> send(String text) async {
    final message = text.trim();
    if (message.isEmpty || busy.value) return;
    lines.add(ChatLine(id: _id(), from: 'me', text: message));
    busy.value = true;
    problem.value = null;
    try {
      final reply = await _clinic.api.chat(message, token: token.value);
      token.value = reply.token;
      human.value = reply.status == ChatStatus.human;
      if (reply.reply.isNotEmpty) lines.add(ChatLine(id: _id(), from: 'maya', text: reply.reply));
      if (human.value) _startPolling();
      unawaited(_save());
      _session.visitsChanged.value++; // Maya may have booked, moved or cancelled a visit
    } on ApiError catch (e) {
      problem.value = e.status == 429
          ? "You're sending messages too quickly. Wait a moment and try again."
          : e.code == 'message_too_long'
              ? e.message
              : "Maya can't answer right now. You can ask for a call back on the Contact tab.";
    } finally {
      busy.value = false;
    }
  }

  void startOver() {
    _poll?.cancel();
    _storage.remove(_key);
    lines.clear();
    token.value = null;
    human.value = false;
    problem.value = null;
  }

  // While a person has the chat, fetch their replies.
  void _startPolling() {
    _poll?.cancel();
    _poll = Timer.periodic(const Duration(seconds: 5), (_) async {
      final t = token.value;
      if (t == null) return;
      try {
        final rows = await _clinic.api.history(t);
        if (rows.length != lines.length) {
          lines.assignAll([for (final r in rows) r.toLine()]);
          unawaited(_save());
        }
      } catch (_) {
        // A missed poll is harmless; the next one retries.
      }
    });
  }

  void _toBottom() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (scroll.hasClients) {
          scroll.animateTo(scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
        }
      });
}
