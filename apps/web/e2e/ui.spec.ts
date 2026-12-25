import { expect, test } from "./support";

test("the theme switch applies at once, survives a reload, and System follows the device", async ({ page, clinic }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto(`/book/${clinic.slug}`);
  const html = page.locator("html");
  const background = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);

  await expect(html).not.toHaveAttribute("data-theme", /.*/); // System by default
  const light = await background();

  await page.getByRole("button", { name: "Dark theme" }).click();
  await expect(html).toHaveAttribute("data-theme", "dark");
  await page.waitForTimeout(700); // the page colour fades over half a second
  const dark = await background();
  expect(dark).not.toBe(light);

  // No flash: the saved choice is on <html> before the page's scripts run.
  await page.reload({ waitUntil: "commit" });
  await expect(html).toHaveAttribute("data-theme", "dark");
  expect(await page.evaluate(() => localStorage.getItem("theme"))).toBe("dark");

  await page.getByRole("button", { name: "Light theme" }).click();
  await expect(html).toHaveAttribute("data-theme", "light");
  await expect.poll(background).toBe(light); // the page colour fades over half a second

  await page.getByRole("button", { name: "System theme" }).click();
  await expect(html).not.toHaveAttribute("data-theme", /.*/);
  expect(await page.evaluate(() => localStorage.getItem("theme"))).toBeNull();
  await page.emulateMedia({ colorScheme: "dark" }); // System now follows the device
  await expect.poll(background).toBe(dark);
});

test("the portal fits a phone: no sideways scrolling on any page", async ({ page, clinic }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["", "/appointments", "/contact"]) {
    await page.goto(`/book/${clinic.slug}${path}`);
    await expect(page.getByRole("navigation", { name: "Booking" })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `sideways overflow on /book/<slug>${path}`).toBeLessThanOrEqual(0);
  }
});

test("the tabs and the chat button can be reached from the keyboard", async ({ page, clinic }) => {
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("link", { name: "Contact" }).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(new RegExp(`/book/${clinic.slug}/contact$`));
  await expect(page.getByRole("link", { name: "Contact" })).toHaveAttribute("aria-current", "page");
  await page.getByRole("button", { name: "Ask Maya" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: /Chat with/ })).toBeVisible();
});
