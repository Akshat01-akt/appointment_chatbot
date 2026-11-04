import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/workspace_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// Phone numbers patients can call (the AI answers) and the log of every call with its transcript.
class CallsController extends GetxController {
  final lines = <VoiceLine>[].obs;
  final log = Rxn<CallLog>();
  final transcripts = <String, List<ChatMessage>>{}.obs;
  final zone = 'UTC'.obs;
  final loading = true.obs;
  final error = RxnString();
  final adding = false.obs;
  final language = 'en'.obs;

  final phone = TextEditingController();
  final transfer = TextEditingController();

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

  bool get canEdit => _auth.can(Area.organization);

  @override
  void onInit() {
    super.onInit();
    load();
  }

  @override
  void onClose() {
    phone.dispose();
    transfer.dispose();
    super.onClose();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      zone.value = (await _repo.organization()).timezone;
      final results = await Future.wait([_repo.voiceLines(), _repo.callLog()]);
      lines.assignAll(results[0] as List<VoiceLine>);
      log.value = results[1] as CallLog;
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> _act(Future<void> Function() action) async {
    error.value = null;
    try {
      await action();
      lines.assignAll(await _repo.voiceLines());
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> addLine() async {
    final number = phone.text.trim();
    if (number.isEmpty) {
      error.value = 'Enter the clinic phone number, for example +918012345678.';
      return;
    }
    await _act(() async {
      await _repo.addVoiceLine(phone: number, transfer: transfer.text.trim(), language: language.value);
      phone.clear();
      transfer.clear();
      adding.value = false;
    });
  }

  Future<void> setLanguage(VoiceLine l, String value) => _act(() => _repo.updateVoiceLine(l.id, {'language': value}));

  Future<void> setRecording(VoiceLine l, bool on) => _act(() => _repo.updateVoiceLine(l.id, {'recording_enabled': on}));

  Future<void> toggleActive(VoiceLine l) => _act(() => _repo.updateVoiceLine(l.id, {'is_active': !l.isActive}));

  Future<void> removeLine(VoiceLine l) async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: Text('Remove ${l.phoneNumber}?'),
        content: const Text('Callers to this number will no longer reach the receptionist.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Remove')),
        ],
      ),
    );
    if (sure == true) await _act(() => _repo.deleteVoiceLine(l.id));
  }

  /// Loads a call's transcript the first time it is opened.
  Future<void> loadTranscript(VoiceCall call) async {
    if (transcripts.containsKey(call.id)) return;
    try {
      transcripts[call.id] = await _repo.callTranscript(call.id);
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }
}
