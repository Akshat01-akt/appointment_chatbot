import { createHmac } from "node:crypto";

import { request as playwrightRequest } from "@playwright/test";

import { expect, PASSWORD, test } from "./support";

const SECRET = process.env.E2E_VOICE_SECRET ?? "e2e-voice-secret";
const API = process.env.E2E_API_URL ?? "http://localhost:8000";

async function phone(event: Record<string, unknown>) {
  const body = JSON.stringify(event);
  const api = await playwrightRequest.newContext();
  const response = await api.post(`${API}/api/v1/voice/webhook`, {
    data: body,
    headers: { "content-type": "application/json", "x-voice-signature": createHmac("sha256", SECRET).update(body).digest("hex") },
  });
  expect(response.status(), await response.text()).toBe(200);
  return response.json();
}

test("an owner connects a number, a patient calls it, and the call and transcript appear in the log", async ({ page, clinic }) => {
  const number = `+9180${Math.floor(10_000_000 + Math.random() * 89_999_999)}`;
  await page.goto("/login");
  await page.getByLabel("Email").fill(clinic.ownerEmail);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /log in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.getByRole("navigation", { name: "Dashboard" }).getByRole("link", { name: "Calls" }).click();
  await page.getByLabel("Clinic phone number").fill(number);
  await page.getByRole("button", { name: "Add number" }).click();
  await expect(page.getByText(number)).toBeVisible();
  await page.getByLabel(`Language for ${number}`).selectOption("hi");
  await expect(page.getByText("Hindi", { exact: true }).first()).toBeVisible();

  const callId = `E2E-${Date.now()}`;
  const opening = await phone({ event: "start", call_id: callId, to: number, from: "+919812345678" });
  expect(opening.say).toContain("AI assistant");
  const emergency = await phone({ event: "speech", call_id: callId, to: number, text: "my mother has chest pain" });
  expect(emergency.say).toContain("112");
  expect(emergency.hangup).toBe(true);
  await phone({ event: "end", call_id: callId, to: number, duration_seconds: 42 });

  await page.reload();
  const row = page.getByRole("button", { name: /5678/ });
  await expect(row).toContainText("Emergency script");
  await expect(row).toContainText("0:42");
  await row.click();
  await expect(page.getByText("my mother has chest pain")).toBeVisible();
  await expect(page.getByText("1 call minutes this month")).toBeVisible();
});
