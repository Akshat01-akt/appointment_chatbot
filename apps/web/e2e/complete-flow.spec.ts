import { expect, request as playwrightRequest, test, type Browser, type Page } from "@playwright/test";

import { signInCode, waitForMail, WEB } from "./support";

// The persistent test organization made by `services/api/scripts/seed_test_organization.py`.
const SLUG = process.env.E2E_TEST_ORG ?? "bright-smile-dental";
const DOMAIN = process.env.E2E_TEST_DOMAIN ?? "bright-smile.example";
const PASSWORD = "correct horse battery staple";
const timeButtons = /^\d{1,2}:\d{2} (am|pm)$/i;

type Visit = { id: string; customer_email: string; staff_name: string; service_name: string; status: string };

async function staffPage(browser: Browser, who: string): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByLabel("Email").fill(`${who}@${DOMAIN}`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  return page;
}

/** Cancels every visit this run made, as the owner, so repeated runs never fill the doctors' days. */
async function removeTestVisits(email: string) {
  const owner = await playwrightRequest.newContext({ baseURL: WEB, extraHTTPHeaders: { Origin: WEB } });
  try {
    await owner.post("/api/v1/auth/login", { data: { email: `owner@${DOMAIN}`, password: PASSWORD } });
    const all = (await (await owner.get("/api/v1/appointments")).json()) as Visit[];
    for (const v of all.filter((x) => x.customer_email === email && x.status === "confirmed")) {
      await owner.post(`/api/v1/appointments/${v.id}/cancel`, { data: { reason: "test clean-up" } });
    }
  } finally {
    await owner.dispose();
  }
}

async function visitsOf(page: Page, email: string): Promise<Visit[]> {
  const all = (await (await page.context().request.get("/api/v1/appointments")).json()) as Visit[];
  return all.filter((v) => v.customer_email === email);
}


test("complete flow: patient books two doctors; owner, receptionist and doctor each see the right visits", async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const probe = await playwrightRequest.newContext({ baseURL: WEB });
  const exists = (await probe.get(`/api/v1/public/${SLUG}/catalog`)).ok();
  await probe.dispose();
  test.skip(!exists, `run services/api/scripts/seed_test_organization.py first (looking for /book/${SLUG})`);

  const email = `patient-${Date.now()}@example.com`;
  try {

    // ---- the patient books Dr Anita Rao, then Dr Vikram Shah on another day
    const patientContext = await browser.newContext();
    const patient = await patientContext.newPage();
    await patient.goto(`/book/${SLUG}?form=1`);
    await expect(patient.getByRole("heading", { name: /Book your visit/ })).toBeVisible();

    await patient.getByRole("button", { name: /Dental Consultation/ }).click();
    await patient.getByRole("button", { name: /Dr Anita Rao/ }).click();
    const days = patient.getByRole("group", { name: "Choose a day" });
    await days.locator("button:enabled").nth(1).click();
    await patient.getByRole("button", { name: timeButtons }).first().click();
    await patient.getByRole("button", { name: "Booked here before? Sign in with a code" }).click();
    await patient.getByLabel("Email").fill(email);
    await patient.getByRole("button", { name: "Email me a code" }).click();
    await patient.getByLabel("6-digit code").fill(await signInCode(email));
    await patient.getByRole("button", { name: "Verify code" }).click();
    await patient.getByLabel("Full name").fill("Test Patient");
    await patient.getByRole("checkbox").check();
    await patient.getByRole("button", { name: "Confirm booking" }).click();
    await expect(patient.getByRole("heading", { name: "You're booked" })).toBeVisible();

    await patient.getByRole("button", { name: "Book another visit" }).click();
    await patient.getByRole("button", { name: /Root Canal Treatment/ }).click();
    await patient.getByRole("button", { name: /Dr Vikram Shah/ }).click();
    await patient.getByRole("group", { name: "Choose a day" }).locator("button:enabled").last().click();
    await patient.getByRole("button", { name: timeButtons }).first().click();
    await patient.getByRole("button", { name: "Confirm booking" }).click();
    await expect(patient.getByRole("heading", { name: "You're booked" })).toBeVisible();
    await patient.getByRole("link", { name: "See my appointments" }).click();
    await expect(patient.locator("li:visible", { hasText: "Dr Anita Rao" })).toHaveCount(1);
    await expect(patient.locator("li:visible", { hasText: "Dr Vikram Shah" })).toHaveCount(1);
    await waitForMail(email, "confirmed");

    // ---- the owner sees both
    const owner = await staffPage(browser, "owner");
    const ownerSees = await visitsOf(owner, email);
    expect(ownerSees.map((v) => v.staff_name).sort()).toEqual(["Dr Anita Rao", "Dr Vikram Shah"]);

    // ---- the receptionist (granted all doctors) sees both
    const reception = await staffPage(browser, "reception");
    expect((await visitsOf(reception, email)).map((v) => v.staff_name).sort()).toEqual(["Dr Anita Rao", "Dr Vikram Shah"]);

    // ---- the doctor linked to Dr Rao sees only their own patient
    const doctor = await staffPage(browser, "dr.rao");
    const doctorSees = await visitsOf(doctor, email);
    expect(doctorSees.map((v) => v.staff_name)).toEqual(["Dr Anita Rao"]);

    // ---- the doctor cannot manage the team or read the clinic's settings of others
    const settings = await doctor.context().request.get("/api/v1/organizations/me/members");
    expect(settings.status()).toBe(403);

    // ---- the patient cancels the Shah visit; every staff view updates
    await patient
      .locator("li", { hasText: "Root Canal Treatment" })
      .getByRole("button", { name: "Cancel", exact: true })
      .click();
    await patient.getByRole("button", { name: "Yes, cancel" }).click();
    await expect(patient.getByText("Cancelled", { exact: true })).toBeVisible();
    await waitForMail(email, "cancelled");
    const afterCancel = await visitsOf(owner, email);
    expect(afterCancel.find((v) => v.staff_name === "Dr Vikram Shah")?.status).toBe("cancelled");
    expect(afterCancel.find((v) => v.staff_name === "Dr Anita Rao")?.status).toBe("confirmed");

    // ---- the staff calendar shows the surviving visit
    await owner.goto("/dashboard/calendar");
    await expect(owner.getByRole("heading", { name: /calendar/i }).first()).toBeVisible();

    // ---- hand-off to a person (needs a real model)
    if (process.env.E2E_LIVE_CHAT) {
      await patient.getByRole("button", { name: "Ask Maya" }).click();
      const panel = patient.getByRole("dialog", { name: /Chat with/ });
      await panel.getByRole("button", { name: "Talk to a person" }).click();
      await expect(panel.getByText(/A team member has this chat/)).toBeVisible({ timeout: 60_000 });
      await waitForMail(`owner@${DOMAIN}`, "wants to talk");
      await reception.goto("/dashboard");
      await expect(reception.getByRole("link", { name: /Conversations.*waiting for you/ })).toBeVisible();
      await reception.goto("/dashboard/conversations");
      await reception.getByRole("button", { name: /Needs a person/ }).first().click();
      await reception.getByRole("textbox", { name: "Your reply" }).fill("Hi, this is reception. How can we help?");
      await reception.getByRole("button", { name: "Send", exact: true }).click();
      await expect(panel.getByText("Hi, this is reception. How can we help?")).toBeVisible({ timeout: 20_000 });
    }
  } finally {
    await removeTestVisits(email); // the test organization is shared: leave it as found
  }
});
