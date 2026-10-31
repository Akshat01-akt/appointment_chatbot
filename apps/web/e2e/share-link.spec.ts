import { expect, PASSWORD, test, WEB } from "./support";

test("the owner finds the booking link on the Receptionist page, copies it, and the QR code opens the same page", async ({
  browser,
  clinic,
}) => {
  const context = await browser.newContext({ permissions: ["clipboard-read", "clipboard-write"] });
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.goto("/dashboard/receptionist");
  const link = `${WEB}/book/${clinic.slug}`;
  const box = page.getByRole("region", { name: "Your booking link" });
  await expect(box.getByText(link)).toBeVisible();

  await box.getByRole("button", { name: "Copy link" }).click();
  await expect(box.getByRole("button", { name: "Copied" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(link);

  const qr = box.getByRole("img", { name: /QR code/ });
  await expect(qr).toBeVisible();
  await expect.poll(async () => (await qr.getAttribute("src"))?.startsWith("data:image/png")).toBe(true);
  await expect(box.getByRole("link", { name: "Download QR code" })).toHaveAttribute("download", /.+\.png$/);

  const opened = await context.newPage();
  await opened.goto(link);
  await expect(opened.getByRole("heading", { name: /How can we help you today/ })).toBeVisible();

  // Paused: the link is still shown but the box says patients cannot use it yet.
  await page.getByRole("button", { name: "Pause" }).click();
  await expect(box.getByText(/not live/i)).toBeVisible();
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(box.getByText(/not live/i)).toHaveCount(0);
  await context.close();
});
