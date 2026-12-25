import { expect, firstSlot, PASSWORD, test, WEB } from "./support";

async function signInOwner(page: import("@playwright/test").Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

test("Patients page lists who booked and can be searched", async ({ page, clinic }) => {
  const name = `Findable ${Date.now()}`;
  const start = await firstSlot(page, clinic, clinic.services.consultation, clinic.doctors.one, 3);
  const booked = await page.context().request.post(`/api/v1/public/${clinic.slug}/patient/appointments/guest`, {
    data: { service_id: clinic.services.consultation, staff_id: clinic.doctors.one, start_at: start, name, email: `p-${Date.now()}@example.com`, consent: true },
    headers: { Origin: WEB },
  });
  expect(booked.status()).toBe(201);

  await signInOwner(page, clinic.ownerEmail);
  await page.getByRole("link", { name: "Patients" }).click();
  await expect(page.getByRole("heading", { name: "Patients" })).toBeVisible();
  await expect(page.getByText(name)).toBeVisible();
  await page.getByLabel("Search patients").fill("zzz-nobody");
  await expect(page.getByText("No one matches that search.")).toBeVisible();
});

test("on a phone the dashboard menu is folded until opened", async ({ page, clinic }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await signInOwner(page, clinic.ownerEmail);
  const menu = page.getByRole("button", { name: "Menu" });
  await expect(menu).toBeVisible();
  await expect(page.getByRole("link", { name: "Patients" })).toBeHidden();
  await menu.click();
  await page.getByRole("link", { name: "Patients" }).click();
  await expect(page.getByRole("heading", { name: "Patients" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Menu" })).toBeVisible(); // folded again on the new page
  await expect(page.getByRole("link", { name: "Staff" })).toBeHidden();
});

test("the receptionist language is picked from a list", async ({ page, clinic }) => {
  await signInOwner(page, clinic.ownerEmail);
  await page.goto("/dashboard/receptionist");
  const language = page.getByLabel("Language");
  await expect(language).toHaveJSProperty("tagName", "SELECT");
  await language.selectOption("Hindi");
  await page.getByRole("button", { name: /^save/i }).click();
  await expect(page.getByRole("status").filter({ hasText: /saved/i })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Language")).toHaveValue("Hindi");
});

test("sign-up shows the password rule and can reveal what is typed", async ({ page }) => {
  await page.goto("/register");
  const password = page.getByLabel("Password", { exact: true });
  await expect(password).toHaveAttribute("placeholder", "At least 12 characters");
  await expect(password).toHaveAttribute("type", "password");
  await page.getByLabel("Show what I type").check();
  await expect(password).toHaveAttribute("type", "text");
});
