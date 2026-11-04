import 'dart:async';

import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../data/models/workspace_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../routes/staff_routes.dart';

/// The Inbox tab: conversations with customers, filtered by who has them. New messages arrive without a refresh.
class InboxController extends GetxController {
  /// null means all conversations.
  static const filters = <(ConversationStatus?, String)>[
    (ConversationStatus.human, 'Needs a person'),
    (ConversationStatus.ai, 'With the receptionist'),
    (ConversationStatus.resolved, 'Resolved'),
    (null, 'All'),
  ];

  final filter = Rxn<ConversationStatus>(ConversationStatus.human);
  final items = <ConversationSummary>[].obs;
  final loading = true.obs;
  final error = RxnString();

  final _repo = Get.find<ClinicRepository>();
  Timer? _poll;

  @override
  void onInit() {
    super.onInit();
    load();
    _poll = Timer.periodic(const Duration(seconds: 10), (_) => load(quiet: true));
  }

  @override
  void onClose() {
    _poll?.cancel();
    super.onClose();
  }

  Future<void> load({bool quiet = false}) async {
    if (!quiet) loading.value = true;
    final wanted = filter.value;
    try {
      final rows = await _repo.conversations(status: wanted?.name);
      if (filter.value == wanted) {
        items.assignAll(rows);
        error.value = null;
      }
    } on ApiError catch (e) {
      if (!quiet) error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> setFilter(ConversationStatus? next) async {
    filter.value = next;
    items.clear();
    await load();
  }

  String get emptyText => filter.value == ConversationStatus.human ? 'Nothing is waiting for you.' : 'No conversations here yet. They appear when customers chat with your receptionist.';

  Future<void> open(ConversationSummary c) async {
    await Get.toNamed<void>(StaffRoutes.conversation, arguments: c);
    load(quiet: true);
  }
}
