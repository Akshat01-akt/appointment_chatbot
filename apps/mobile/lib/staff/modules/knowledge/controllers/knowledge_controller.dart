import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/workspace_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// What the receptionist knows: FAQs and text it answers from, and a box to test what it would find.
class KnowledgeController extends GetxController {
  final docs = <KnowledgeDoc>[].obs;
  final loading = true.obs;
  final error = RxnString();
  final editingId = RxnString();
  final hits = Rxn<List<SearchHit>>();
  final searching = false.obs;

  final query = TextEditingController();
  final editText = TextEditingController();

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

  bool get canEdit => _auth.can(Area.knowledge);

  @override
  void onInit() {
    super.onInit();
    load();
  }

  @override
  void onClose() {
    query.dispose();
    editText.dispose();
    super.onClose();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      docs.assignAll(await _repo.knowledge());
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
      await load();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<bool> addFaq(String question, String answer) async {
    if (question.trim().isEmpty || answer.trim().isEmpty) {
      error.value = 'Write both the question and the answer.';
      return false;
    }
    await _act(() => _repo.addFaq(question.trim(), answer.trim()));
    return error.value == null;
  }

  Future<bool> addText(String title, String content) async {
    if (title.trim().isEmpty || content.trim().isEmpty) {
      error.value = 'Give it a title and some text.';
      return false;
    }
    await _act(() => _repo.addText(title.trim(), content.trim()));
    return error.value == null;
  }

  void startEdit(KnowledgeDoc d) {
    editingId.value = d.id;
    editText.text = d.content;
  }

  void cancelEdit() => editingId.value = null;

  Future<void> saveEdit(KnowledgeDoc d) async {
    await _act(() => _repo.updateKnowledge(d.id, editText.text));
    if (error.value == null) editingId.value = null;
  }

  Future<void> reindex(KnowledgeDoc d) => _act(() => _repo.reindexKnowledge(d.id));

  Future<void> remove(KnowledgeDoc d) async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: Text('Delete ${d.title}?'),
        content: const Text('The receptionist will stop using it in answers.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Delete')),
        ],
      ),
    );
    if (sure == true) await _act(() => _repo.deleteKnowledge(d.id));
  }

  Future<void> search() async {
    final q = query.text.trim();
    if (q.isEmpty) return;
    searching.value = true;
    error.value = null;
    try {
      hits.value = await _repo.searchKnowledge(q);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      searching.value = false;
    }
  }
}
