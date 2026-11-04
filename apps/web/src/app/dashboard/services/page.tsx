"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { drop } from "@/components/animations/presets";
import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { ServiceForm } from "@/components/dashboard/services/service-form";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useMe, useServices } from "@/lib/queries";
import { formatPrice } from "@/lib/time";
import { canWrite } from "@/lib/types";
import type { Service } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

export default function ServicesPage() {
  const role = useMe().data?.memberships[0]?.role;
  const writable = canWrite(role, "services");
  const services = useServices();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Service | "new" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["services"] });
  const toggle = useMutation({
    mutationFn: (s: Service) => api(`/services/${s.id}`, { method: "PATCH", body: { is_active: !s.is_active } }),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (s: Service) => api(`/services/${s.id}`, { method: "DELETE" }),
    onSuccess: refresh,
    onError: (e) => setActionError(e instanceof ApiError ? e.message : "Could not delete the service."),
  });

  return (
    <>
      <PageHeader title="Services" description="What customers can book, and the rules for each." />
      {actionError ? <div className="mb-4"><FormMessage>{actionError}</FormMessage></div> : null}

      {services.isPending ? (
        <Loading className="text-slate">Loading services…</Loading>
      ) : services.isError ? (
        <FormMessage>{services.error.message}</FormMessage>
      ) : services.data.length === 0 ? (
        <div className="panel flex items-center gap-4 border-dashed! p-5 text-slate">
          <span aria-hidden className="empty-orb" />
          <p>No services yet. Add the first thing customers can book.</p>
        </div>
      ) : (
        <div className="overflow-x-auto panel">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <caption className="sr-only">Services offered</caption>
            <thead className="border-b border-line text-slate">
              <tr>
                <th scope="col" className="p-4 font-medium">Service</th>
                <th scope="col" className="p-4 font-medium">Duration</th>
                <th scope="col" className="p-4 font-medium">Buffers</th>
                <th scope="col" className="p-4 font-medium">Price</th>
                <th scope="col" className="p-4 font-medium">Status</th>
                {writable ? <th scope="col" className="p-4 font-medium"><span className="sr-only">Actions</span></th> : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              <AnimatePresence initial={false}>
              {services.data.map((s, i) => (
                <motion.tr
                  key={s.id}
                  layout="position"
                  initial={{ opacity: 0, x: -16 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 24 }}
                  transition={{ duration: 0.3, delay: i * 0.05, ease: [0.2, 0.7, 0.2, 1] }}
                  className="row-hover"
                >
                  <th scope="row" className="p-4 font-semibold">{s.name}</th>
                  <td className="p-4">{s.duration_minutes} min</td>
                  <td className="p-4">{s.buffer_before_minutes} / {s.buffer_after_minutes} min</td>
                  <td className="p-4">{formatPrice(s.price_minor, s.currency)}</td>
                  <td className="p-4">
                    <span className="status-pill" data-on={s.is_active || undefined}>{s.is_active ? "Bookable" : "Not bookable"}</span>
                  </td>
                  {writable ? (
                    <td className="space-x-2 p-4 text-right">
                      <Button type="button" variant="secondary" size="sm" onClick={() => setEditing(s)} aria-label={`Edit ${s.name}`}>Edit</Button>
                      <Button type="button" variant="ghost" size="sm" onClick={() => toggle.mutate(s)} aria-label={`${s.is_active ? "Deactivate" : "Activate"} ${s.name}`}>
                        {s.is_active ? "Deactivate" : "Activate"}
                      </Button>
                      <Button
                        type="button"
                        variant="danger-outline"
                        size="sm"
                        onClick={() => {
                          setActionError(null);
                          remove.mutate(s);
                        }}
                        aria-label={`Delete ${s.name}`}
                      >
                        Delete
                      </Button>
                    </td>
                  ) : null}
                </motion.tr>
              ))}
              </AnimatePresence>
            </tbody>
          </table>
        </div>
      )}

      {writable ? (
        <div className="mt-6">
          <AnimatePresence mode="wait" initial={false}>
            {editing ? (
              <motion.div key={editing === "new" ? "new" : editing.id} {...drop}>
                <ServiceForm
                  service={editing === "new" ? undefined : editing}
                  onDone={() => setEditing(null)}
                />
              </motion.div>
            ) : (
              <motion.div key="add" {...drop}>
                <Button onClick={() => setEditing("new")}>Add a service</Button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      ) : (
        <p className="mt-4 text-sm text-slate">Only owners and admins can change services.</p>
      )}
    </>
  );
}
