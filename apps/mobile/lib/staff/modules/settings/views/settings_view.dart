import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../core/permissions.dart';
import '../../../widgets/forms.dart';
import '../controllers/settings_controller.dart';

class SettingsView extends GetView<SettingsController> {
  const SettingsView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    Widget section(String title, List<Widget> children, {int index = 0}) => Reveal(
          index: index,
          child: Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [Text(title, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)), const SizedBox(height: 12), ...children],
              ),
            ),
          ),
        );
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Settings', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(() {
        if (c.loading.value && c.org.value == null) return const Center(child: CircularProgressIndicator());
        return ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            FormNotice(c.error.value),
            FormNotice(c.notice.value, error: false),
            section('Account', [
              Text(c.auth.user?.fullName ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
              Text('${c.auth.user?.email ?? ''} · ${c.auth.role?.label ?? ''}', style: TextStyle(color: t.slate)),
              if (!c.auth.emailVerified) TextButton(onPressed: c.openVerify, child: const Text('Verify your email')),
            ]),
            section(
              'Business',
              [
                FormInput(key: const Key('biz-name'), label: 'Business name', controller: c.bizName, enabled: c.canEditBusiness),
                const SizedBox(height: 12),
                FormInput(label: 'Time zone', controller: c.bizZone, enabled: c.canEditBusiness),
                const SizedBox(height: 12),
                FormInput(label: 'Industry (optional)', controller: c.bizIndustry, enabled: c.canEditBusiness),
                if (c.canEditBusiness) ...[const SizedBox(height: 14), FilledButton(key: const Key('save-business'), onPressed: c.saveBusiness, child: const Text('Save changes'))] else Padding(padding: const EdgeInsets.only(top: 10), child: Text('Only owners and admins can change business details.', style: TextStyle(color: t.slate, fontSize: 13))),
              ],
              index: 1,
            ),
            if (c.canSeeTeam)
              section(
                'Team',
                [
                  for (final m in c.members)
                    ListTile(
                      key: Key('member-${m.userId}'),
                      contentPadding: EdgeInsets.zero,
                      title: Text(m.fullName, style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text(m.email),
                      trailing: c.canChangeRole(m)
                          ? DropdownButton<Role>(
                              value: m.role,
                              underline: const SizedBox.shrink(),
                              onChanged: (r) => r == null || r == m.role ? null : c.changeRole(m, r),
                              items: [for (final r in {...c.inviteRoles, m.role}) DropdownMenuItem(value: r, child: Text(r.label))],
                            )
                          : Text(m.role.label, style: TextStyle(color: t.slate)),
                    ),
                  if (c.canInvite && c.inviteRoles.isNotEmpty) ...[
                    const Divider(height: 28),
                    Text('Invite someone', style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
                    const SizedBox(height: 10),
                    FormInput(key: const Key('invite-email'), label: 'Email', controller: c.inviteEmail, keyboard: TextInputType.emailAddress),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<Role>(
                      key: const Key('invite-role'),
                      initialValue: c.inviteRole.value,
                      decoration: const InputDecoration(labelText: 'Role'),
                      items: [for (final r in c.inviteRoles) DropdownMenuItem(value: r, child: Text(r.label))],
                      onChanged: (r) => c.inviteRole.value = r ?? c.inviteRole.value,
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton(onPressed: c.sendInvite, child: const Text('Send invitation')),
                  ],
                ],
                index: 2,
              ),
            section(
              'Locations',
              [
                if (c.locations.isEmpty) Text('No locations yet.', style: TextStyle(color: t.slate)),
                for (final l in c.locations)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(l.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                    subtitle: Text([l.address, l.timezone].whereType<String>().join(' · ')),
                    trailing: c.canEditLocations ? IconButton(tooltip: 'Delete ${l.name}', onPressed: () => c.deleteLocation(l), icon: Icon(Icons.delete_outline_rounded, color: t.danger)) : null,
                  ),
                if (c.canEditLocations) ...[
                  const Divider(height: 28),
                  FormInput(key: const Key('loc-name'), label: 'Add a location: name', controller: c.locName),
                  const SizedBox(height: 12),
                  FormInput(label: 'Address (optional)', controller: c.locAddress),
                  const SizedBox(height: 12),
                  OutlinedButton(onPressed: c.addLocation, child: const Text('Add location')),
                ],
              ],
              index: 3,
            ),
            Padding(padding: const EdgeInsets.fromLTRB(4, 0, 4, 24), child: Text('Email sending and email templates are set up on the website for now.', style: TextStyle(color: t.slate, fontSize: 12))),
          ],
        );
      }),
    );
  }
}
