import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/workspace_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// One conversation: the messages, a reply box for roles that may reply, and resolve / hand back.
/// Route argument: the [ConversationSummary] that was tapped.
class ConversationController extends GetxController {
  ConversationController([ConversationSummary? opened]) : summary = opened ?? Get.arguments as ConversationSummary;

  final ConversationSummary summary;

  final detail = Rxn<ConversationDetail>();
  final loading = true.obs;
  final sending = false.obs;
  final error = RxnString();
  final zone = 'UTC'.obs;
  final reply = TextEditingController();
  final scroll = ScrollController();

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();
  Timer? _poll;

  bool get canReply => _auth.can(Area.conversations);
  ConversationStatus get status => detail.value?.summary.status ?? summary.status;

  @override
  void onInit() {
    super.onInit();
    _repo.organization().then((o) => zone.value = o.timezone).catchError((Object _) => zone.value); // timestamps fall back to UTC
    load();
    _poll = Timer.periodic(const Duration(seconds: 5), (_) => load(quiet: true));
  }

  @override
  void onClose() {
    _poll?.cancel();
    reply.dispose();
    scroll.dispose();
    super.onClose();
  }

  Future<void> load({bool quiet = false}) async {
    if (!quiet) loading.value = true;
    try {
      final fresh = await _repo.conversation(summary.id);
      final grew = fresh.messages.length != (detail.value?.messages.length ?? -1);
      detail.value = fresh;
      if (grew) _toBottom();
    } on ApiError catch (e) {
      if (!quiet) error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  void _toBottom() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (scroll.hasClients) scroll.jumpTo(scroll.position.maxScrollExtent);
      });

  Future<void> send() async {
    final text = reply.text.trim();
    if (text.isEmpty || sending.value) return;
    sending.value = true;
    error.value = null;
    try {
      await _repo.reply(summary.id, text);
      reply.clear();
      await load(quiet: true);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      sending.value = false;
    }
  }

  Future<void> _act(Future<void> Function() action) async {
    error.value = null;
    try {
      await action();
      await load(quiet: true);
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> resolve() => _act(() => _repo.resolveConversation(summary.id));

  Future<void> handBack() => _act(() => _repo.returnToAssistant(summary.id));
}
