import { type Page } from "@playwright/test";

import { createClinic, expect, PASSWORD, test, type Clinic } from "./support";

const PAYLOAD = "<img src=x onerror=window.__xss=1>";

let clinic: Clinic;

test.beforeAll(async () => {
  clinic = await createClinic();
});

test.afterAll(async () => {
  await clinic.owner.dispose();
});

async function sendHello(page: Page, text: string) {
  await page.goto(`/book/${clinic.slug}`);
  await page.getByLabel("or type here").fill(text);
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByLabel("Conversation with Maya")).toContainText(text);
  // the conversation is saved in this tab's sessionStorage once the reply arrives
  await expect
    .poll(() =>
      page.evaluate((k) => sessionStorage.getItem(k), `maya:${clinic.slug}`),
    )
    .toContain('"token"');
}

test("two visitors on the same clinic never see each other's messages", async ({
  browser,
}) => {
  const a = await browser.newContext();
  const b = await browser.newContext();
  try {
    const pageA = await a.newPage();
    const pageB = await b.newPage();
    const secret = `isolation-check-${Date.now()}`;
    await sendHello(pageA, secret);
    await pageB.goto(`/book/${clinic.slug}`);
    await expect(pageB.getByLabel("or type here")).toBeVisible();
    await expect(pageB.getByLabel("Conversation with Maya")).not.toContainText(
      secret,
    );
    expect(
      await pageB.evaluate(
        (k) => sessionStorage.getItem(k),
        `maya:${clinic.slug}`,
      ),
    ).toBeNull();
    // B sending its own message does not pull A's thread in either
    await pageB.getByLabel("or type here").fill("hello from B");
    await pageB.getByRole("button", { name: "Send", exact: true }).click();
    await expect(pageB.getByLabel("Conversation with Maya")).toContainText(
      "hello from B",
    );
    await expect(pageB.getByLabel("Conversation with Maya")).not.toContainText(
      secret,
    );
    // and A, reloading, still has only its own
    await pageA.reload();
    await expect(pageA.getByLabel("Conversation with Maya")).not.toContainText(
      "hello from B",
    );
  } finally {
    await a.close();
    await b.close();
  }
});

test("specialty and qualification names with HTML render as plain text on the dashboard and the patient page", async ({
  page,
}) => {
  const sp = await clinic.owner.post("/api/v1/masters/specialties", {
    data: { name: PAYLOAD, starter_services: [] },
  });
  expect(sp.status()).toBe(201);
  const ql = await clinic.owner.post("/api/v1/masters/qualifications", {
    data: { name: PAYLOAD },
  });
  expect(ql.status()).toBe(201);
  const doctor = await clinic.owner.post("/api/v1/staff", {
    data: {
      name: "Dr Escaped",
      title: "Doctor",
      specialty_id: ((await sp.json()) as { id: string }).id,
      qualification_ids: [((await ql.json()) as { id: string }).id],
    },
  });
  expect(doctor.status()).toBe(201);

  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await page.goto("/dashboard/staff");
  await page.getByRole("button", { name: "Manage Dr Escaped" }).click();
  const card = page.getByRole("region", { name: "Specialty for Dr Escaped" });
  await expect(card.getByRole("option", { name: PAYLOAD })).toHaveCount(1);
  await expect(
    card.getByRole("checkbox", { name: PAYLOAD, exact: true }),
  ).toBeChecked();
  await expect(page.locator("img[src='x']")).toHaveCount(0);
  expect(
    await page.evaluate(() => (window as unknown as { __xss?: number }).__xss),
  ).toBeUndefined();

  await page.goto(`/book/${clinic.slug}`);
  await expect(page.locator("li", { hasText: "Dr Escaped" })).toContainText(
    PAYLOAD,
  );
  await expect(page.locator("img[src='x']")).toHaveCount(0);
  expect(
    await page.evaluate(() => (window as unknown as { __xss?: number }).__xss),
  ).toBeUndefined();
});
