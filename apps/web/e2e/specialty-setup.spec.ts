import { request as playwrightRequest, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

import { createClinic, expect, mailCode, mailsTo, PASSWORD, test, WEB, type Clinic } from "./support";

type Named = { id: string; name: string };

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

async function sharedId(clinic: Clinic, kind: "specialties" | "qualifications", name: string) {
  const all = (await (await clinic.owner.get(`/api/v1/masters/${kind}`)).json()) as Named[];
  return all.find((x) => x.name === name)!.id;
}

async function addDoctor(clinic: Clinic, name: string, specialtyId?: string) {
  const response = await clinic.owner.post("/api/v1/staff", { data: { name, title: "Doctor", specialty_id: specialtyId ?? null } });
  expect(response.status()).toBe(201);
  return ((await response.json()) as { id: string }).id;
}

async function mailToken(address: string, subjectPart: string) {
  let token = "";
  await expect
    .poll(async () => {
      const found = (await mailsTo(address)).find((m) => m.subject.toLowerCase().includes(subjectPart));
      token = found?.text.match(/token=([\w-]+)/)?.[1] ?? "";
      return token;
    })
    .not.toBe("");
  return token;
}

test.describe("specialty and qualification setup", () => {
  test("an owner creates a dermatologist, picks MD and adds the starter services", async ({ page }) => {
    const clinic = await createClinic();
    try {
      await signIn(page, clinic.ownerEmail);
      await page.goto("/dashboard/staff");
      await page.getByRole("button", { name: "Add a staff member" }).click();
      await page.getByLabel("Name", { exact: true }).fill("Dr Skin Care");
      await page.getByLabel("Specialty", { exact: true }).selectOption({ label: "Dermatologist" });
      await page.getByRole("checkbox", { name: "MD", exact: true }).check();
      await page.getByRole("button", { name: "Add staff member" }).click();

      await page.getByRole("button", { name: "Manage Dr Skin Care" }).click();
      const card = page.getByRole("region", { name: "Specialty for Dr Skin Care" });
      await expect(card.getByLabel("Specialty")).toHaveValue(await sharedId(clinic, "specialties", "Dermatologist"));
      await expect(card.getByRole("checkbox", { name: "MD", exact: true })).toBeChecked();

      const preview = card.getByRole("list", { name: "Starter services to add" });
      await expect(preview).toContainText("Skin Consultation");
      await expect(preview).toContainText("Acne Treatment Review");
      await expect(preview).toContainText("20 min");
      await card.getByRole("button", { name: "Add starter services" }).click();
      await expect(card.getByRole("status")).toContainText("Added");

      const services = page.getByRole("region", { name: "Services for Dr Skin Care" });
      await expect(services.getByRole("checkbox", { name: "Acne Treatment Review" })).toBeChecked();
      await expect(services.getByRole("checkbox", { name: "Skin Consultation" })).toBeChecked();
    } finally {
      await clinic.owner.dispose();
    }
  });

  test("an owner adds their own specialty and assigns it, which clears the checklist item", async ({ page }) => {
    const clinic = await createClinic();
    try {
      const staffId = await addDoctor(clinic, "Dr Custom Care");
      await signIn(page, clinic.ownerEmail);
      const checklistItem = page
        .getByRole("region", { name: "Get ready for your first booking" })
        .locator("li", { hasText: "Set a specialty for each doctor" });
      // The checklist renders only once locations, services, staff and hours have loaded, so wait for it first.
      await expect(page.getByRole("region", { name: "Get ready for your first booking" }).getByRole("progressbar")).toBeVisible();
      await expect(checklistItem).toHaveAttribute("data-done", "false"); // Dr Custom Care has no specialty yet
      await page.goto("/dashboard/staff");
      await page.getByRole("button", { name: "Add your own specialty" }).click();
      const dialog = page.getByRole("dialog", { name: "Add your own specialty" });
      await dialog.getByLabel("Name", { exact: true }).fill("Trichology");
      await dialog.getByLabel("Keywords").fill("hair loss, scalp");
      await dialog.getByRole("button", { name: "Add a starter service" }).click();
      await dialog.getByLabel("Starter service name").fill("Scalp Check");
      await dialog.getByLabel("Minutes").fill("25");
      await dialog.getByRole("button", { name: "Save specialty" }).click();
      await expect(dialog).toBeHidden();

      await page.getByRole("button", { name: "Manage Dr Custom Care" }).click();
      const card = page.getByRole("region", { name: "Specialty for Dr Custom Care" });
      await card.getByLabel("Specialty").selectOption({ label: "Trichology" });
      await expect(card.getByRole("list", { name: "Starter services to add" })).toContainText("Scalp Check");
      await expect(card.getByRole("list", { name: "Starter services to add" })).toContainText("25 min");
      await expect.poll(async () => {
        const rows = (await (await clinic.owner.get("/api/v1/staff")).json()) as { id: string; specialty_id: string | null }[];
        return rows.find((s) => s.id === staffId)?.specialty_id ?? null;
      }).not.toBeNull();

      await page.getByRole("button", { name: "Add your own qualification" }).click();
      const qualification = page.getByRole("dialog", { name: "Add your own qualification" });
      await qualification.getByLabel("Name", { exact: true }).fill("Fellowship in Trichology");
      await qualification.getByRole("button", { name: "Save qualification" }).click();
      await expect(card.getByRole("checkbox", { name: "Fellowship in Trichology" })).toBeVisible();

      await page.goto("/dashboard");
      await expect(checklistItem).toHaveAttribute("data-done", "true");
    } finally {
      await clinic.owner.dispose();
    }
  });

  test("a receptionist sees the specialty but not the custom-entry or starter-service controls", async ({ page }) => {
    const clinic = await createClinic();
    const email = `reception-${randomUUID().slice(0, 8)}@example.com`;
    try {
      const doctorId = await addDoctor(clinic, "Dr Visible", await sharedId(clinic, "specialties", "Dermatologist"));
      await clinic.owner.post("/api/v1/auth/verify-email", { data: { email: clinic.ownerEmail, code: await mailCode(clinic.ownerEmail, "verify") } });
      const invited = await clinic.owner.post("/api/v1/organizations/me/invitations", { data: { email, role: "receptionist" } });
      expect(invited.status()).toBe(201);
      const person = await playwrightRequest.newContext({ baseURL: WEB, extraHTTPHeaders: { Origin: WEB } });
      expect((await person.post("/api/v1/auth/register", { data: { email, password: PASSWORD, full_name: "Reception Person" } })).status()).toBe(201);
      await person.post("/api/v1/auth/verify-email", { data: { email, code: await mailCode(email, "verify") } });
      expect((await person.post("/api/v1/invitations/accept", { data: { token: await mailToken(email, "invit") } })).status()).toBe(204);
      await person.dispose();
      const members = (await (await clinic.owner.get("/api/v1/organizations/me/members")).json()) as { user_id: string; email: string }[];
      const branches = (await (await clinic.owner.get("/api/v1/locations")).json()) as { id: string }[];
      const access = await clinic.owner.put(`/api/v1/organizations/me/members/${members.find((m) => m.email === email)!.user_id}/access`, {
        data: { grant_staff_ids: [doctorId], location_ids: [branches[0].id] },
      });
      expect(access.status()).toBe(200);

      await signIn(page, email);
      await page.goto("/dashboard/staff");
      await page.getByRole("button", { name: "View Dr Visible" }).click();
      const card = page.getByRole("region", { name: "Specialty for Dr Visible" });
      await expect(card.getByLabel("Specialty")).toBeDisabled();
      await expect(card.getByLabel("Specialty")).toHaveValue(await sharedId(clinic, "specialties", "Dermatologist"));
      await expect(card.getByRole("button", { name: "Add starter services" })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Add your own specialty" })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Add your own qualification" })).toHaveCount(0);
    } finally {
      await clinic.owner.dispose();
    }
  });
});
