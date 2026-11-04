import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../app/core/api.dart';
import '../../app/core/theme.dart';
import '../../app/services/server_service.dart';
import '../../app/widgets/cards.dart';
import '../core/validators.dart';

/// Screen frame for sign-in and account screens: gradient title, subtitle, and the form in a tilting glass card.
class AuthFrame extends StatelessWidget {
  const AuthFrame({super.key, required this.title, required this.subtitle, required this.child, this.footer});

  final String title;
  final String subtitle;
  final Widget child;
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Reveal(
                    child: Row(
                      children: [
                        Container(
                          width: 36,
                          height: 36,
                          decoration: BoxDecoration(borderRadius: BorderRadius.circular(11), color: t.booked),
                          child: Icon(Icons.check_rounded, color: t.onBtn, size: 22),
                        ),
                        const SizedBox(width: 10),
                        const Text('AI Receptionist', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 17)),
                      ],
                    ),
                  ),
                  const SizedBox(height: 28),
                  Reveal(
                    index: 1,
                    child: ShaderMask(
                      shaderCallback: (r) => LinearGradient(colors: [t.ink, t.booked, Tokens.violet]).createShader(r),
                      child: Text(title, style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800, color: Colors.white)),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Reveal(index: 2, child: Text(subtitle, style: TextStyle(color: t.slate, fontSize: 15))),
                  const SizedBox(height: 22),
                  Reveal(index: 3, child: TiltCard(maxDegrees: 3, child: GlassCard(child: child))),
                  if (footer != null) ...[const SizedBox(height: 16), Reveal(index: 4, child: footer!)],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// A text field with its error shown underneath (errors come from the controller, per field).
class FormInput extends StatefulWidget {
  const FormInput({super.key, required this.label, required this.controller, this.error, this.hint, this.keyboard, this.obscure = false, this.autofocus = false, this.onSubmitted, this.maxLength, this.textInputAction, this.maxLines = 1, this.enabled = true});

  final String label;
  final TextEditingController controller;
  final String? error;
  final String? hint;
  final TextInputType? keyboard;
  final bool obscure;
  final bool autofocus;
  final ValueChanged<String>? onSubmitted;
  final int? maxLength;
  final TextInputAction? textInputAction;
  final int maxLines;
  final bool enabled;

  @override
  State<FormInput> createState() => _FormInputState();
}

class _FormInputState extends State<FormInput> {
  late bool _hidden = widget.obscure;

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: widget.controller,
      enabled: widget.enabled,
      obscureText: _hidden,
      autofocus: widget.autofocus,
      keyboardType: widget.keyboard,
      autocorrect: false,
      enableSuggestions: !widget.obscure,
      maxLength: widget.maxLength,
      maxLines: widget.obscure ? 1 : widget.maxLines,
      textInputAction: widget.textInputAction,
      onSubmitted: widget.onSubmitted,
      decoration: InputDecoration(
        labelText: widget.label,
        hintText: widget.hint,
        errorText: widget.error,
        counterText: '',
        suffixIcon: widget.obscure
            ? IconButton(
                tooltip: _hidden ? 'Show password' : 'Hide password',
                icon: Icon(_hidden ? Icons.visibility_rounded : Icons.visibility_off_rounded),
                onPressed: () => setState(() => _hidden = !_hidden),
              )
            : null,
      ),
    );
  }
}

/// A full-width primary button that shows a spinner while its action runs.
class BusyButton extends StatelessWidget {
  const BusyButton({super.key, required this.label, required this.busy, required this.onPressed, this.outlined = false});

  final String label;
  final bool busy;
  final VoidCallback? onPressed;
  final bool outlined;

  @override
  Widget build(BuildContext context) {
    final child = busy ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5)) : Text(label);
    return Pressable(
      child: outlined
          ? OutlinedButton(onPressed: busy ? null : onPressed, child: child)
          : FilledButton(onPressed: busy ? null : onPressed, child: child),
    );
  }
}

/// A message under a form: errors in red, notices in the accent colour.
class FormNotice extends StatelessWidget {
  const FormNotice(this.text, {super.key, this.error = true});

  final String? text;
  final bool error;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return AnimatedSize(
      duration: const Duration(milliseconds: 250),
      child: text == null
          ? const SizedBox(width: double.infinity)
          : Container(
              width: double.infinity,
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: error ? t.danger.withValues(alpha: 0.12) : t.bookedSoft, borderRadius: BorderRadius.circular(12)),
              child: Text(text!, style: TextStyle(color: error ? t.danger : t.ink)),
            ),
    );
  }
}

/// Mixin for form screens' controllers: a busy flag, a form-level error, and field errors.
mixin FormBusy on GetxController {
  final busy = false.obs;
  final error = RxnString();
  final fieldErrors = <String, String>{}.obs;

  String? fieldError(String name) => fieldErrors[name];

  /// A message under a field goes away as soon as the person starts typing in that field again.
  /// Call once from `onInit` with the fields that can show a message.
  void clearOnEdit(Map<String, TextEditingController> fields) {
    fields.forEach((key, controller) => controller.addListener(() {
          if (fieldErrors.containsKey(key)) fieldErrors.remove(key);
        }));
  }

  /// Runs [action] with the busy flag on; anything thrown becomes the form error. Returns true on success.
  Future<bool> run(Future<void> Function() action) async {
    busy.value = true;
    error.value = null;
    try {
      await action();
      return true;
    } catch (e) {
      error.value = e is ApiError && e.status == 0 && Get.isRegistered<ServerService>() ? Get.find<ServerService>().unreachableMessage() : describeError(e);
      return false;
    } finally {
      busy.value = false;
    }
  }
}
