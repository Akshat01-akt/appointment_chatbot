import { bookViaApi, createClinic, expect, firstSlot, signInCode, signInPatient, test, waitForMail } from "./support";

const timeButtons = /^\d{1,2}:\d{2} (am|pm)$/i;

test("a first-time patient books a doctor with just an email, and the clinic sees the visit", async ({ page, clinic }) => {
    const email = `meera-${Date.now()}@example.com`;

  await page.goto(`/book/${clinic.slug}?form=1`);
  await expect(page.getByRole("heading", { name: /Book your visit/ })).toBeVisible();

  await page.getByRole("button", { name: /Root Canal Treatment/ }).click();
  await page.getByRole("button", { name: /Dr Test Two/ }).click();

  // Dr Test Two works Tuesdays and Thursdays: in a 14-day strip that is exactly four open days.
  const days = page.getByRole("group", { name: "Choose a day" });
  await expect(days.locator("button:enabled")).toHaveCount(4);
  await expect(days.locator("button:disabled")).toHaveCount(10);

  await days.locator("button:enabled").nth(1).click();
  await page.getByRole("button", { name: timeButtons }).first().click();

  // No sign-in needed: an email address is enough to book.
  await page.getByLabel("Email").fill(email);

  await page.getByLabel("Full name").fill("Meera Iyer");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm booking" }).click();

  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();

  const visits = ((await (await clinic.owner.get("/api/v1/appointments")).json()) as { customer_email: string }[]).filter(
    (v) => v.customer_email === email,
  );
  expect(visits).toHaveLength(1);
  expect(visits[0]).toMatchObject({ customer_email: email, staff_name: "Dr Test Two", status: "confirmed" });

  const mail = await waitForMail(email, "confirmed");
  expect(mail.text).toContain("Dr Test Two");
  expect(mail.text).toContain(`/book/${clinic.slug}/appointments`);
});

test("a second visit on the same day is refused with a way forward", async ({ page, clinic }) => {
    const email = `one-per-day-${Date.now()}@example.com`;
  await signInPatient(page, clinic, email);
  const first = await firstSlot(page, clinic, clinic.services.consultation, clinic.doctors.one, 1);
  await bookViaApi(page, clinic, { service_id: clinic.services.consultation, staff_id: clinic.doctors.one, start_at: first });

  await page.goto(`/book/${clinic.slug}?form=1`);
  await page.getByRole("button", { name: /Dental Consultation/ }).click();
  await page.getByRole("button", { name: /Dr Test One/ }).click();
  const days = page.getByRole("group", { name: "Choose a day" });
  await days.locator("button:enabled").nth(1).click(); // tomorrow: the same day as the first visit
  await page.getByRole("button", { name: timeButtons }).last().click();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm booking" }).click();

  await expect(page.getByRole("alert").filter({ hasText: "already have a visit that day" })).toBeVisible();
  await expect(page.getByRole("link", { name: "change it under My appointments" })).toBeVisible();
  const mine = ((await (await clinic.owner.get("/api/v1/appointments")).json()) as { customer_email: string }[]).filter(
    (v) => v.customer_email === email,
  );
  expect(mine).toHaveLength(1);
});

test("My appointments: move a visit, then cancel it, with an email each", async ({ page, clinic }) => {
    const email = `manage-${Date.now()}@example.com`;
  await signInPatient(page, clinic, email);
  const start = await firstSlot(page, clinic, clinic.services.consultation, clinic.doctors.one, 2);
  const booked = await bookViaApi(page, clinic, {
    service_id: clinic.services.consultation,
    staff_id: clinic.doctors.one,
    start_at: start,
  });

  await page.goto(`/book/${clinic.slug}/appointments`);
  await expect(page.getByText("Dental Consultation")).toBeVisible();
  await page.getByRole("button", { name: "Reschedule" }).click();
  const dialog = page.getByRole("dialog", { name: "Move your visit" });
  await dialog.getByRole("group", { name: "Choose a day" }).locator("button:enabled").nth(4).click();
  await dialog.getByRole("button", { name: timeButtons }).nth(2).click();
  await dialog.getByRole("button", { name: /^Move to/ }).click();
  await expect(dialog).toBeHidden();

  const moved = (await (await page.context().request.get(`/api/v1/public/${clinic.slug}/patient/appointments`)).json()) as {
    id: string;
    start_at: string;
  }[];
  expect(moved[0].id).toBe(booked.id);
  expect(moved[0].start_at).not.toBe(start);

  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await page.getByRole("button", { name: "Yes, cancel" }).click();
  await expect(page.getByText("Cancelled", { exact: true })).toBeVisible();
  await expect(page.getByText("No upcoming visits")).toBeVisible();

  await waitForMail(email, "rescheduled");
  await waitForMail(email, "cancelled");
});

test("signed out, My appointments asks for an email code and then shows the visits", async ({ page, browser, clinic }) => {
    const email = `later-${Date.now()}@example.com`;

  // The visit is made earlier, in another browser.
  const earlier = await browser.newContext();
  const earlierPage = await earlier.newPage();
  await signInPatient(earlierPage, clinic, email);
  const spent = await signInCode(email); // the code used by that first sign-in
  const start = await firstSlot(earlierPage, clinic, clinic.services.consultation, clinic.doctors.one, 2);
  await bookViaApi(earlierPage, clinic, { service_id: clinic.services.consultation, staff_id: clinic.doctors.one, start_at: start });
  await earlier.close();

  await page.goto(`/book/${clinic.slug}/appointments`);
  await expect(page.getByRole("heading", { name: "My appointments" })).toBeVisible();
  await expect(page.getByText("Dental Consultation")).toHaveCount(0); // nothing before signing in
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Email me a code" }).click();
  await page.getByLabel("6-digit code").fill(await signInCode(email, spent));
  await page.getByRole("button", { name: "Verify code" }).click();
  await expect(page.getByText("Dental Consultation")).toBeVisible();
  await expect(page.getByText(`Signed in as ${email}`)).toBeVisible();
});

test("a wrong sign-in code is explained, not hidden", async ({ page, clinic }) => {
    const email = `wrong-${Date.now()}@example.com`;
  await page.goto(`/book/${clinic.slug}/appointments`);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Email me a code" }).click();
  await signInCode(email);
  await page.getByLabel("6-digit code").fill("000000");
  await page.getByRole("button", { name: "Verify code" }).click();
  await expect(page.getByText("That code is wrong or has expired.")).toBeVisible();
});

test("Contact: a call-back request reaches the inbox, alerts the team, and shows on the dashboard badge", async ({
  page,
  browser,
}) => {
  const clinic = await createClinic();

  await page.goto(`/book/${clinic.slug}/contact`);
  await page.getByRole("button", { name: "Request a call back" }).click(); // empty form
  await expect(page.getByText("Enter your name.")).toBeVisible();
  await expect(page.getByText("Tick the box so we know we may call you.")).toBeVisible();

  await page.getByLabel("Your name").fill("Kavita Rao");
  await page.getByLabel("Phone number").fill("+91 98200 11122");
  await page.getByLabel("Best time to call (optional)").fill("after 5 pm");
  await page.getByLabel(/What would you like to talk about/).fill("My son has a loose tooth.");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Request a call back" }).click();
  await expect(page.getByText("We've got your request")).toBeVisible();

  const inbox = await (await clinic.owner.get("/api/v1/conversations?status_filter=human")).json();
  expect(inbox).toHaveLength(1);
  expect(inbox[0]).toMatchObject({ customer_name: "Kavita Rao", handoff_reason: "Call-back request" });

  const alert = await waitForMail(clinic.ownerEmail, "wants to talk");
  expect(alert.text).toContain("+91 98200 11122");

  // The owner sees it on the dashboard.
  const staff = await browser.newContext();
  const dashboard = await staff.newPage();
  await dashboard.goto("/login");
  await dashboard.getByLabel("Email").fill(clinic.ownerEmail);
  await dashboard.getByLabel("Password").fill("correct horse battery staple");
  await dashboard.getByRole("button", { name: /log in/i }).click();
  await expect(dashboard.getByRole("link", { name: /Conversations.*1 waiting for you/ })).toBeVisible();
  await staff.close();
});

test("an unpublished clinic has no booking page", async ({ page }) => {
  const clinic = await createClinic({ publish: false });
  await page.goto(`/book/${clinic.slug}`);
  await expect(page.getByRole("heading", { name: "This booking page isn't available" })).toBeVisible();
  await page.goto("/book/no-such-clinic");
  await expect(page.getByRole("heading", { name: "This booking page isn't available" })).toBeVisible();
});

test("after booking, the confirmation's link leads to a My appointments page that can be used", async ({
  page,
  clinic,
}) => {
  const email = `link-${Date.now()}@example.com`;
  await signInPatient(page, clinic, email);
  await page.goto(`/book/${clinic.slug}?form=1`);
  await page.getByRole("button", { name: /Dental Consultation/ }).click();
  await page.getByRole("button", { name: /Dr Test One/ }).click();
  await page.getByRole("group", { name: "Choose a day" }).locator("button:enabled").nth(3).click();
  await page.getByRole("button", { name: timeButtons }).first().click();
  await page.getByLabel("Full name").fill("Link Patient");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm booking" }).click();
  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();

  await page.getByRole("link", { name: "See my appointments" }).click();
  await expect(page).toHaveURL(new RegExp(`/book/${clinic.slug}/appointments$`));
  // The confirmation pop-up must not keep the page behind it inactive.
  await page.getByRole("button", { name: "Cancel", exact: true }).click({ timeout: 5_000 });
  await expect(page.getByRole("button", { name: "Yes, cancel" })).toBeVisible();
});

test("a first-time patient can add the booked visit to their calendar", async ({ page, clinic }) => {
  await page.goto(`/book/${clinic.slug}?form=1`);
  await page.getByRole("button", { name: /Dental Consultation/ }).click();
  await page.getByRole("button", { name: /Dr Test One/ }).click();
  await page.getByRole("group", { name: "Choose a day" }).locator("button:enabled").nth(1).click();
  await page.getByRole("button", { name: timeButtons }).first().click();
  await page.getByLabel("Email").fill(`cal-${Date.now()}@example.com`);
  await page.getByLabel("Full name").fill("Cal Patient");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm booking" }).click();
  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Add to calendar" }).click()]);
  expect(download.suggestedFilename()).toMatch(/\.ics$/);
  const path = await download.path();
  const text = (await import("node:fs")).readFileSync(path!, "utf8");
  expect(text).toContain("BEGIN:VEVENT");
});
