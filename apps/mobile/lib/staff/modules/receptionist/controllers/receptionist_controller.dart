import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/auth_models.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

class PreviewLine {
  const PreviewLine(this.fromMe, this.text);

  final bool fromMe;
  final String text;
}

/// How the receptionist talks, its publish state, and a place to try it. Changing it needs the receptionist
/// write permission; reading it needs only the read permission.
class ReceptionistController extends GetxController {
  final config = Rxn<ReceptionistConfig>();
  final slug = ''.obs;
  final loading = true.obs;
  final saving = false.obs;
  final saved = false.obs;
  final error = RxnString();
  final tone = 'friendly'.obs;

  final name = TextEditingController();
  final greeting = TextEditingController();
  final language = TextEditingController();
  final fallback = TextEditingController();
  final handoff = TextEditingController();

  // The preview chat.
  final preview = <PreviewLine>[].obs;
  final previewBusy = false.obs;
  final previewInput = TextEditingController();
  String? _conversationId;

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

  bool get canEdit => _auth.can(Area.receptionist);

  static const tones = ['friendly', 'professional', 'casual'];

  @override
  void onInit() {
    super.onInit();
    load();
  }

  @override
  void onClose() {
    for (final c in [name, greeting, language, fallback, handoff, previewInput]) {
      c.dispose();
    }
    super.onClose();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      final results = await Future.wait([_repo.receptionist(), _repo.organization()]);
      if (isClosed) return; // the screen was left before the answer came; its text fields are gone
      final c = results[0] as ReceptionistConfig;
      config.value = c;
      slug.value = (results[1] as Organization).slug;
      name.text = c.name;
      greeting.text = c.greeting;
      language.text = c.language;
      fallback.text = c.fallbackMessage;
      handoff.text = c.handoffInstructions ?? '';
      tone.value = c.tone;
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> save() async {
    if (name.text.trim().isEmpty || greeting.text.trim().isEmpty || fallback.text.trim().isEmpty) {
      error.value = 'Fill in the name, the greeting and what to say when it cannot help.';
      return;
    }
    saving.value = true;
    saved.value = false;
    error.value = null;
    try {
      await _repo.saveReceptionist({
        'name': name.text.trim(),
        'greeting': greeting.text.trim(),
        'tone': tone.value,
        'language': language.text.trim().isEmpty ? 'en' : language.text.trim(),
        'fallback_message': fallback.text.trim(),
        'handoff_instructions': handoff.text.trim().isEmpty ? null : handoff.text.trim(),
      });
      saved.value = true;
      config.value = await _repo.receptionist();
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      saving.value = false;
    }
  }

  Future<void> setPublished(bool publish) async {
    error.value = null;
    try {
      await (publish ? _repo.publishReceptionist() : _repo.pauseReceptionist());
      config.value = await _repo.receptionist();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  String statusText(ReceptionistConfig c) => switch (c.status) {
        'published' => 'Published. Customers can chat with it.',
        'paused' => 'Paused. Customers cannot chat with it until you publish again.',
        _ => 'Draft. Customers cannot chat with it yet.',
      };

  Future<void> sendPreview() async {
    final text = previewInput.text.trim();
    if (text.isEmpty || previewBusy.value) return;
    previewInput.clear();
    preview.add(PreviewLine(true, text));
    previewBusy.value = true;
    try {
      final r = await _repo.previewReceptionist(text, _conversationId);
      _conversationId = r.conversationId;
      if (r.reply.isNotEmpty) preview.add(PreviewLine(false, r.reply));
    } on ApiError catch (e) {
      preview.add(PreviewLine(false, e.message));
    } finally {
      previewBusy.value = false;
    }
  }

  void restartPreview() {
    preview.clear();
    _conversationId = null;
  }
}
