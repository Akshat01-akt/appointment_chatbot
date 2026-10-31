import { expect, test } from "./support";

test("Ask Maya shows the clinic's quick answers and opens them", async ({ page, clinic }) => {
  await page.goto(`/book/${clinic.slug}/contact`);
  await page.getByRole("button", { name: "Ask Maya" }).click();
  const panel = page.getByRole("dialog", { name: /Chat with/ });
  await expect(panel).toBeVisible();
  const faq = panel.getByRole("button", { name: "Is there parking?" });
  await expect(faq).toHaveAttribute("aria-expanded", "false");
  await faq.click();
  await expect(faq).toHaveAttribute("aria-expanded", "true");
  await expect(panel.getByText("Free parking is in the basement.")).toBeVisible();
  await panel.getByRole("button", { name: "Close chat" }).click();
  await expect(panel).toBeHidden();
});

test("Ask Maya answers a message in the chat and keeps it after a reload", async ({ page, clinic }) => {
  test.setTimeout(90_000);
  await page.goto(`/book/${clinic.slug}/contact`);
  await page.getByRole("button", { name: "Ask Maya" }).click();
  const panel = page.getByRole("dialog", { name: /Chat with/ });
  await panel.getByLabel("Message").fill("Is there parking for patients?");
  await panel.getByRole("button", { name: "Send", exact: true }).click();
  await expect(panel.getByText("Is there parking for patients?")).toBeVisible();
  // The wording of the answer depends on the model; what matters is that a reply arrives.
  await expect(panel.getByText(/is typing/)).toBeHidden({ timeout: 60_000 });
  await expect(panel.getByRole("alert")).toHaveCount(0);

  await page.reload();
  await page.getByRole("button", { name: "Ask Maya" }).click();
  await expect(page.getByRole("dialog", { name: /Chat with/ }).getByText("Is there parking for patients?")).toBeVisible();
});

// Needs a real model (LLM_PROVIDER=anthropic or openai): the mock cannot decide to hand over.
test("asking for a person hands the chat over; the team's reply appears in the patient's window", async ({
  page,
  clinic,
}) => {
  test.skip(!process.env.E2E_LIVE_CHAT, "set E2E_LIVE_CHAT=1 to run against a real model");
  test.setTimeout(120_000);
  await page.goto(`/book/${clinic.slug}/contact`);
  await page.getByRole("button", { name: "Ask Maya" }).click();
  const panel = page.getByRole("dialog", { name: /Chat with/ });
  await panel.getByRole("button", { name: "Talk to a person" }).click();
  await expect(panel.getByText(/A team member has this chat/)).toBeVisible({ timeout: 60_000 });

  const inbox = await (await clinic.owner.get("/api/v1/conversations?status_filter=human")).json();
  expect(inbox).toHaveLength(1);
  const reply = await clinic.owner.post(`/api/v1/conversations/${inbox[0].id}/messages`, {
    data: { content: "Hi, this is the front desk. How can I help?" },
    headers: { Origin: process.env.E2E_BASE_URL ?? "http://localhost:3000" },
  });
  expect(reply.status()).toBe(201);
  await expect(panel.getByText("Hi, this is the front desk. How can I help?")).toBeVisible({ timeout: 20_000 });
});
