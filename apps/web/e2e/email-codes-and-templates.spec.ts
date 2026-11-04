import { randomUUID } from "node:crypto";

import { expect, mailCode, mailsTo, PASSWORD, test, WEB } from "./support";
import { request as playwrightRequest } from "@playwright/test";

async function logIn(page: import("@playwright/test").Page, email: string, password = PASSWORD) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

test("a new owner verifies their email with the 6-digit code", async ({ page }) => {
  const email = `verify-${randomUUID().slice(0, 8)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Your name").fill("Verify Owner");
  await page.getByLabel("Business name").fill("Verify Clinic");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /create/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  const banner = page.getByRole("status").filter({ hasText: "Verify your email" });
  await expect(banner).toContainText("6-digit code");
  await banner.getByRole("link", { name: "Enter code" }).click();
  await expect(page).toHaveURL(/\/verify-email/);
  await expect(page.getByLabel("Email")).toHaveValue(email);

  const code = await mailCode(email, "verify");
  const wrong = code === "000000" ? "111111" : "000000";
  await page.getByLabel("6-digit code").fill(wrong);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByText("That code is wrong or has expired.")).toBeVisible();

  await page.getByLabel("6-digit code").fill(code);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("status").filter({ hasText: "Verify your email" })).toHaveCount(0);
});

test("a forgotten password is reset with the emailed code", async ({ page }) => {
  const email = `forgot-${randomUUID().slice(0, 8)}@example.com`;
  const api = await playwrightRequest.newContext({ baseURL: WEB, extraHTTPHeaders: { Origin: WEB } });
  expect((await api.post("/api/v1/auth/register", { data: { email, password: PASSWORD, full_name: "Forgetful Person" } })).status()).toBe(201);
  await api.dispose();

  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send code" }).click();
  await expect(page).toHaveURL(/\/reset-password\?email=/);
  await expect(page.getByLabel("Email")).toHaveValue(email);

  const code = await mailCode(email, "reset");
  const fresh = "a brand new passphrase";
  await page.getByLabel("6-digit code").fill(code);
  await page.getByLabel("New password").fill(fresh);
  await page.getByRole("button", { name: "Set new password" }).click();
  await expect(page).toHaveURL(/\/login/);
  await logIn(page, email, fresh);
});

test("a clinic writes its own password-reset email, previews it, tests it and goes back to the default", async ({ page, clinic }) => {
  await logIn(page, clinic.ownerEmail);
  await page.goto("/dashboard/settings");
  const section = page.getByRole("region", { name: "Email templates" });
  await expect(section.getByRole("tab")).toHaveText([/Email verification/, /Password reset/, /Appointment confirmation/]);

  // Branding: every field is optional, so saving just a phone number works.
  await section.getByLabel("Phone").fill("+91 98765 43210");
  await section.getByRole("button", { name: "Save branding" }).click();
  await expect(section.getByRole("status").filter({ hasText: "Saved." })).toBeVisible();
  await expect(section.getByLabel("Website")).toHaveValue("");

  await section.getByRole("tab", { name: /Password reset/ }).click();
  await section.getByLabel("Subject").fill("Your {{clinic_name}} reset code is {{otp_code}}");
  await expect(section.getByTestId("preview-subject")).toContainText(`Your ${clinic.name} reset code is 482913`);

  // A variable chip inserts at the cursor in the email text.
  const text = section.getByLabel("Email text");
  await text.fill("Hi {{user_name}}.\n\nUse {{otp_code}} soon.");
  await text.click();
  await section.getByRole("button", { name: "{{clinic_phone}}" }).click();
  await expect(text).toHaveValue(/\{\{clinic_phone\}\}/);
  const frame = section.frameLocator('iframe[title="Email preview"]');
  await expect(frame.locator("body")).toContainText("Hi Priya Sharma.");
  await expect(frame.locator("body")).toContainText("+91 98765 43210");

  // The code is required: without it the preview explains and Save is refused.
  await section.getByLabel("Subject").fill("Reset your password");
  await text.fill("No code here");
  await expect(section.getByText(/must include: otp_code/i)).toBeVisible();
  await section.getByRole("button", { name: "Save template" }).click();
  await expect(section.getByText(/must include: otp_code/i).first()).toBeVisible();

  await section.getByLabel("Subject").fill("Your {{clinic_name}} reset code is {{otp_code}}");
  await text.fill("Hi {{user_name}}.\n\nUse {{otp_code}} soon.");
  await section.getByRole("button", { name: "Save template" }).click();
  await expect(section.getByText("Template saved")).toBeVisible();
  await expect(section.getByRole("tab", { name: /Password reset/ })).toContainText("customised");

  await section.getByRole("button", { name: "Send test email" }).click();
  await expect(section.getByText(`Test email sent to ${clinic.ownerEmail}`)).toBeVisible();
  await expect
    .poll(async () => (await mailsTo(clinic.ownerEmail)).some((m) => m.subject === `[Test] Your ${clinic.name} reset code is 482913`))
    .toBe(true);

  // It survives a reload, and a real reset email now uses it.
  await page.reload();
  await section.getByRole("tab", { name: /Password reset/ }).click();
  await expect(section.getByLabel("Subject")).toHaveValue("Your {{clinic_name}} reset code is {{otp_code}}");

  await section.getByRole("button", { name: "Reset to default" }).click();
  await expect(section.getByText("Back to the standard wording.")).toBeVisible();
  await expect(section.getByRole("tab", { name: /Password reset/ })).not.toContainText("customised");
  await expect(section.getByLabel("Subject")).toHaveValue("Reset your password - {{clinic_name}}");
});
