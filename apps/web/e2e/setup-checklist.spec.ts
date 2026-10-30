import { expect, PASSWORD, test, WEB } from "./support";
import { request as playwrightRequest } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("a brand-new clinic is walked through setup, and the booking link is one click away", async ({ page, context }) => {
  const id = randomUUID().slice(0, 8);
  const email = `fresh-${id}@example.com`;
  const api = await playwrightRequest.newContext({ baseURL: WEB, extraHTTPHeaders: { Origin: WEB } });
  const registered = await api.post("/api/v1/auth/register", {
    data: { email, password: PASSWORD, full_name: "Fresh Owner", organization_name: `Fresh ${id}`, timezone: "Asia/Kolkata" },
  });
  expect(registered.status()).toBe(201);
  await api.dispose();

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  const checklist = page.getByRole("region", { name: "Get ready for your first booking" });
  await expect(checklist).toBeVisible();
  await expect(checklist.getByRole("progressbar", { name: "Setup progress" })).toHaveAttribute("aria-valuenow", "0");
  await expect(checklist.getByRole("link", { name: "Open settings" })).toBeVisible(); // the next step is the highlighted one

  // Add a service (through the signed-in session): that step ticks off, the rest stay open.
  const created = await page.context().request.post("/api/v1/services", {
    data: { name: "Consultation", duration_minutes: 30, price_minor: 50000, lead_time_minutes: 0 },
    headers: { Origin: WEB },
  });
  expect(created.status()).toBe(201);
  await page.goto("/dashboard");
  await expect(checklist.locator('li[data-done="true"]')).toHaveCount(1);

  // The booking link shortcut copies the public link and warns that it is not live yet.
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const bar = page.getByRole("region", { name: "Your booking link" });
  await expect(bar).toContainText("Not live yet");
  await bar.getByRole("button", { name: "Copy link" }).click();
  await expect(bar.getByRole("button", { name: "Copied" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toMatch(/\/book\/fresh-/);
});

test("a fully set-up clinic sees no checklist", async ({ page, clinic }) => {
  // The shared test clinic has services, doctors, hours and a published receptionist; add the contact details.
  const location = await clinic.owner.post("/api/v1/locations", {
    data: { name: "Main", timezone: "Asia/Kolkata", address: "12 MG Road, Pune", phone: "+91 98765 43210" },
  });
  expect(location.status()).toBe(201);
  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("region", { name: "Your booking link" })).toBeVisible();
  await page.waitForLoadState("networkidle"); // the checklist loads its data after the page appears
  await expect(page.getByRole("region", { name: "Get ready for your first booking" })).toHaveCount(0);
});
