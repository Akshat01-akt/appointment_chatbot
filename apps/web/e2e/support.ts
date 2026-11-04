import { expect, request as playwrightRequest, test as base, type APIRequestContext, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

export const WEB = process.env.E2E_BASE_URL ?? "http://localhost:3000";
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
export const PASSWORD = "correct horse battery staple";

const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6];

type Hours = Record<number, [string, string][]>;

export type Clinic = {
  slug: string;
  name: string;
  ownerEmail: string;
  owner: APIRequestContext; // signed in as the clinic owner
  services: { consultation: string; rootCanal: string };
  doctors: { one: string; two: string };
};

function rules(hours: Hours) {
  return Object.entries(hours).flatMap(([weekday, spans]) =>
    spans.map(([start, end]) => ({ weekday: Number(weekday), start_time: `${start}:00`, end_time: `${end}:00` })),
  );
}

async function ok<T = unknown>(response: Awaited<ReturnType<APIRequestContext["post"]>>, status = 200): Promise<T> {
  expect(response.status(), `${response.url()}: ${await response.text()}`).toBe(status);
  return (response.status() === 204 ? undefined : await response.json()) as T;
}

/** A fresh clinic with two doctors: Dr Test One works every day, Dr Test Two only Tuesdays and Thursdays. */
export async function createClinic(options: { publish?: boolean } = {}): Promise<Clinic> {
  const id = randomUUID().slice(0, 8);
  const ownerEmail = `owner-${id}@example.com`;
  const name = `E2E Dental ${id}`;
  const owner = await playwrightRequest.newContext({ baseURL: WEB, extraHTTPHeaders: { Origin: WEB } });

  await ok(
    await owner.post("/api/v1/auth/register", {
      data: { email: ownerEmail, password: PASSWORD, full_name: "E2E Owner", organization_name: name, timezone: "Asia/Kolkata" },
    }),
    201,
  );
  const service = async (serviceName: string, minutes: number) =>
    (
      await ok<{ id: string }>(
        await owner.post("/api/v1/services", {
          data: { name: serviceName, duration_minutes: minutes, price_minor: 50000, lead_time_minutes: 0 },
        }),
        201,
      )
    ).id;
  const consultation = await service("Dental Consultation", 30);
  const rootCanal = await service("Root Canal Treatment", 90);

  const specialties = await ok<{ id: string; name: string }[]>(await owner.get("/api/v1/masters/specialties"));
  const dentist = specialties.find((s) => s.name === "Dentist")!.id;
  const doctor = async (doctorName: string, hours: Hours) => {
    const { id: staffId } = await ok<{ id: string }>(
      await owner.post("/api/v1/staff", {
        data: { name: doctorName, title: "Dentist", service_ids: [consultation, rootCanal], specialty_id: dentist },
      }),
      201,
    );
    await ok(await owner.put(`/api/v1/staff/${staffId}/availability`, { data: { rules: rules(hours) } }));
    return staffId;
  };
  const one = await doctor("Dr Test One", Object.fromEntries(ALL_DAYS.map((d) => [d, [["09:00", "21:00"]]])) as Hours);
  const two = await doctor("Dr Test Two", { 1: [["12:00", "20:00"]], 3: [["12:00", "20:00"]] });

  await ok(
    await owner.post("/api/v1/knowledge/documents", {
      data: { kind: "faq", question: "Is there parking?", answer: "Free parking is in the basement." },
    }),
    201,
  );
  if (options.publish !== false) await ok(await owner.post("/api/v1/receptionist/publish"));
  const org = await ok<{ slug: string }>(await owner.get("/api/v1/organizations/me"));
  return { slug: org.slug, name, ownerEmail, owner, services: { consultation, rootCanal }, doctors: { one, two } };
}

type MailSummary = { ID: string; Subject: string; Created: string };

export async function mailsTo(address: string): Promise<{ subject: string; text: string }[]> {
  const mail = await playwrightRequest.newContext({ baseURL: MAILPIT });
  try {
    const list = await (await mail.get(`/api/v1/search?query=${encodeURIComponent(`to:${address}`)}`)).json();
    const messages: MailSummary[] = list.messages ?? [];
    return await Promise.all(
      messages.map(async (m) => {
        const body = await (await mail.get(`/api/v1/message/${m.ID}`)).json();
        return { subject: m.Subject as string, text: body.Text as string };
      }),
    );
  } finally {
    await mail.dispose();
  }
}

/** Waits for the newest sign-in email to `address` and returns its 6-digit code. Pass `spent` (an
 *  earlier, already used code) to wait for a newer email instead of returning that one. */
export async function signInCode(address: string, spent?: string): Promise<string> {
  let code = "";
  await expect
    .poll(
      async () => {
        const latest = (await mailsTo(address)).find((m) => m.subject.toLowerCase().includes("sign-in code"));
        code = latest?.text.match(/\b(\d{6})\b/)?.[1] ?? "";
        return code === spent ? "" : code;
      },
      { message: `sign-in code emailed to ${address}`, timeout: 15_000 },
    )
    .toMatch(/^\d{6}$/);
  return code;
}

/** The 6-digit code in the newest email to `address` whose subject contains `subjectPart`. */
export async function mailCode(address: string, subjectPart: string, spent?: string): Promise<string> {
  let code = "";
  await expect
    .poll(
      async () => {
        const latest = (await mailsTo(address)).find((m) => m.subject.toLowerCase().includes(subjectPart.toLowerCase()));
        code = latest?.text.match(/\b(\d{6})\b/)?.[1] ?? "";
        return code === spent ? "" : code;
      },
      { message: `a ${subjectPart} code emailed to ${address}`, timeout: 15_000 },
    )
    .toMatch(/^\d{6}$/);
  return code;
}

export async function waitForMail(address: string, subjectPart: string) {
  let found: { subject: string; text: string } | undefined;
  await expect
    .poll(
      async () => {
        found = (await mailsTo(address)).find((m) => m.subject.toLowerCase().includes(subjectPart.toLowerCase()));
        return Boolean(found);
      },
      { message: `an email to ${address} with "${subjectPart}" in the subject`, timeout: 15_000 },
    )
    .toBe(true);
  return found!;
}

/** Signs a patient in through the API, so the browser context holds the patient cookie. */
export async function signInPatient(page: Page, clinic: Clinic, email: string) {
  const api = page.context().request;
  const base = `/api/v1/public/${clinic.slug}/patient`;
  const headers = { Origin: WEB };
  await ok(await api.post(`${base}/otp`, { data: { email }, headers }), 204);
  const code = await signInCode(email);
  await ok(await api.post(`${base}/verify`, { data: { email, code }, headers }));
}

/** Books a visit through the patient API (the page's own cookie), starting at `startAt`. */
export async function bookViaApi(
  page: Page,
  clinic: Clinic,
  body: { service_id: string; staff_id?: string; start_at: string; name?: string },
) {
  const response = await page.context().request.post(`/api/v1/public/${clinic.slug}/patient/appointments`, {
    data: { name: "E2E Patient", consent: true, ...body },
    headers: { Origin: WEB },
  });
  return ok<{ id: string; start_at: string }>(response, 201);
}

/** The first free slot (UTC ISO) for a service at a doctor on the n-th day from tomorrow. */
export async function firstSlot(page: Page, clinic: Clinic, serviceId: string, staffId: string, daysAhead: number) {
  for (let extra = 0; extra < 14; extra++) {
    const day = new Date(Date.now() + (daysAhead + extra) * 86_400_000).toLocaleDateString("en-CA", {
      timeZone: "Asia/Kolkata",
    });
    const slots = (await (
      await page.context().request.get(
        `/api/v1/public/${clinic.slug}/availability?service_id=${serviceId}&date=${day}&staff_id=${staffId}`,
      )
    ).json()) as { start_at: string }[];
    if (slots.length > 0) return slots[0].start_at;
  }
  throw new Error("no free slot in the next two weeks");
}

/** `clinic` is one clinic shared by the whole run: registering is rate limited (10 a minute), so
 *  tests use their own unique patient emails instead of their own clinic. */
export const test = base.extend<object, { clinic: Clinic }>({
  clinic: [
    async ({}, use) => {
      const clinic = await createClinic();
      await use(clinic);
      await clinic.owner.dispose();
    },
    { scope: "worker" },
  ],
});

export { expect };
