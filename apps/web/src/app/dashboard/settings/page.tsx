"use client";

import { PageHeader } from "@/components/dashboard/page-header";
import { LocationsSection } from "@/components/dashboard/settings/locations-section";
import { MailSection } from "@/components/dashboard/settings/mail-section";
import { OrganizationForm } from "@/components/dashboard/settings/organization-form";
import { TeamSection } from "@/components/dashboard/settings/team-section";
import { FormMessage } from "@/components/auth-shell";
import { useMe, useOrganization } from "@/lib/queries";
import { Loading } from "@/components/ui/loading";
import { canWrite } from "@/lib/types";

export default function SettingsPage() {
  const me = useMe();
  const organization = useOrganization();
  const role = me.data?.memberships[0]?.role;

  return (
    <>
      <PageHeader title="Settings" description="Your business details, team, locations and email." />
      {organization.isPending ? (
        <Loading className="text-slate">Loading…</Loading>
      ) : organization.isError ? (
        <FormMessage>{organization.error.message}</FormMessage>
      ) : (
        <div className="grid gap-10">
          <section aria-labelledby="business">
            <h2 id="business" className="mb-3 font-display text-xl font-bold">Business</h2>
            <OrganizationForm organization={organization.data} canEdit={canWrite(role, "organization")} />
          </section>
          <section aria-labelledby="team">
            <h2 id="team" className="mb-3 font-display text-xl font-bold">Team</h2>
            <TeamSection canView={canWrite(role, "members")} canInvite={canWrite(role, "members")} />
          </section>
          <section aria-labelledby="locations">
            <h2 id="locations" className="mb-3 font-display text-xl font-bold">Locations</h2>
            <LocationsSection canEdit={canWrite(role, "locations")} defaultTimezone={organization.data.timezone} />
          </section>
          {canWrite(role, "organization") ? (
            <section aria-labelledby="mail">
              <h2 id="mail" className="mb-3 font-display text-xl font-bold">Email</h2>
              <MailSection timeZone={organization.data.timezone} />
            </section>
          ) : null}
        </div>
      )}
    </>
  );
}
