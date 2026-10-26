"use client";

import { PageHeader } from "@/components/dashboard/page-header";
import { LocationsSection } from "@/components/dashboard/settings/locations-section";
import { OrganizationForm } from "@/components/dashboard/settings/organization-form";
import { TeamSection } from "@/components/dashboard/settings/team-section";
import { FormMessage } from "@/components/auth-shell";
import { useMe, useOrganization } from "@/lib/queries";

export default function SettingsPage() {
  const me = useMe();
  const organization = useOrganization();
  const role = me.data?.memberships[0]?.role;
  const isAdmin = role === "owner" || role === "admin";

  return (
    <>
      <PageHeader title="Settings" description="Your business details, team and locations." />
      {organization.isPending ? (
        <p className="text-slate" role="status">Loading…</p>
      ) : organization.isError ? (
        <FormMessage>{organization.error.message}</FormMessage>
      ) : (
        <div className="grid gap-10">
          <section aria-labelledby="business">
            <h2 id="business" className="mb-3 font-display text-xl font-bold">Business</h2>
            <OrganizationForm organization={organization.data} canEdit={isAdmin} />
          </section>
          <section aria-labelledby="team">
            <h2 id="team" className="mb-3 font-display text-xl font-bold">Team</h2>
            <TeamSection canView={isAdmin || role === "receptionist_manager"} canInvite={isAdmin} />
          </section>
          <section aria-labelledby="locations">
            <h2 id="locations" className="mb-3 font-display text-xl font-bold">Locations</h2>
            <LocationsSection canEdit={isAdmin} defaultTimezone={organization.data.timezone} />
          </section>
        </div>
      )}
    </>
  );
}
