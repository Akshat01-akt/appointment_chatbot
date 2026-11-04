import { expect, PASSWORD, test } from "./support";

test("an owner sets up the clinic's own mail account in Settings; the password is never shown again", async ({ page, clinic }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.goto("/dashboard/settings");
  const section = page.getByRole("region", { name: "Email", exact: true });
  await expect(section.getByRole("status", { name: "Mail status" })).toContainText("Not set up");
  await expect(section.getByRole("button", { name: "Send test email" })).toBeDisabled();

  await section.getByLabel("Email address").fill("reception@gmail.com");
  await section.getByLabel("App password").fill("abcdefghijklmnop");
  await section.getByLabel("Sender name (optional)").fill("Bright Smile");
  await section.getByRole("button", { name: "Save" }).click();
  await expect(section.getByRole("status", { name: "Mail status" })).toContainText("Saved as reception@gmail.com");

  // After a reload the secret is gone from the page; only a hint that one is saved remains.
  await page.reload();
  await expect(section.getByLabel("Email address")).toHaveValue("reception@gmail.com");
  await expect(section.getByLabel("App password")).toHaveValue("");
  await expect(section.getByLabel("App password")).toHaveAttribute("placeholder", /Saved/);
  expect(await page.content()).not.toContain("abcdefghijklmnop");

  // The test email uses the clinic account only: with a made-up password it must say so.
  await section.getByRole("button", { name: "Send test email" }).click();
  await expect(section.getByRole("alert")).toContainText(/app password|connect/i, { timeout: 30_000 });
  await expect(section.getByRole("status", { name: "Mail status" })).toContainText("Not working");

  await section.getByRole("button", { name: "Stop using this account" }).click();
  await expect(section.getByRole("status", { name: "Mail status" })).toContainText("Not set up");
});

test("choosing another mail server asks for its details", async ({ page, clinic }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await page.goto("/dashboard/settings");
  const section = page.getByRole("region", { name: "Email", exact: true });
  await expect(section.getByLabel("Mail server")).toHaveCount(0);
  await section.getByLabel("Mail provider").selectOption("custom");
  await expect(section.getByLabel("Mail server")).toBeVisible();
  await expect(section.getByLabel("Port")).toHaveValue("587");
  await expect(section.getByLabel("Send emails from")).toBeVisible();
  await section.getByRole("button", { name: "Save" }).click();
  await expect(section.getByText("Enter the email address you send from.")).toBeVisible();
});
