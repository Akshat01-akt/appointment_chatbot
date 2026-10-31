import { type Page } from "@playwright/test";

import { createClinic, type Clinic, expect, test } from "./support";

// The chat reply is stubbed: these tests are about the page, not about what a live model says.
const REPLY =
  "For a skin rash I can book you with Dr Skin Expert, a dermatologist. Shall I look at times?";

let clinic: Clinic;

test.beforeAll(async () => {
  clinic = await createClinic();
  const specialties = (await (
    await clinic.owner.get("/api/v1/masters/specialties")
  ).json()) as { id: string; name: string }[];
  const derm = specialties.find((s) => /dermatolog/i.test(s.name))!;
  const created = await clinic.owner.post("/api/v1/staff", {
    data: {
      name: "Dr Skin Expert",
      title: "Dermatologist",
      service_ids: [clinic.services.consultation],
      specialty_id: derm.id,
    },
  });
  expect(created.status()).toBe(201);
});

test.afterAll(async () => {
  await clinic.owner.dispose();
});

async function stubChat(page: Page, reply = REPLY) {
  const sent: string[] = [];
  await page.route("**/public/*/chat", async (route) => {
    sent.push(route.request().postDataJSON().message);
    await route.fulfill({
      json: { reply, conversation_token: "tok-1", status: "ai" },
    });
  });
  return sent;
}

/** A browser with a scripted microphone and a speaker that records what it is asked to say. */
async function fakeSpeech(
  page: Page,
  mode: "phrase" | "denied" | "silent" | "none",
  phrase = "I have a skin rash",
) {
  await page.addInitScript(
    ({ mode, phrase }) => {
      const w = window as unknown as Record<string, unknown>;
      if (mode === "none") {
        for (const key of [
          "SpeechRecognition",
          "webkitSpeechRecognition",
          "speechSynthesis",
        ]) {
          Object.defineProperty(window, key, {
            value: undefined,
            configurable: true,
          });
        }
        return;
      }
      class FakeRecognition {
        onstart: (() => void) | null = null;
        onresult: ((e: unknown) => void) | null = null;
        onerror: ((e: unknown) => void) | null = null;
        onend: (() => void) | null = null;
        start() {
          setTimeout(() => {
            this.onstart?.();
            if (mode === "denied" || mode === "silent") {
              this.onerror?.({
                error: mode === "denied" ? "not-allowed" : "no-speech",
              });
              this.onend?.();
              return;
            }
            const alt = { transcript: phrase, confidence: 1 };
            const result = Object.assign([alt], { isFinal: true });
            this.onresult?.({
              resultIndex: 0,
              results: Object.assign([result], { length: 1 }),
            });
            this.onend?.();
          }, 50);
        }
        stop() {
          this.onend?.();
        }
        abort() {
          this.onend?.();
        }
      }
      w.SpeechRecognition = FakeRecognition;
      w.webkitSpeechRecognition = FakeRecognition;
      w.__spoken = [] as string[];
      Object.defineProperty(window, "speechSynthesis", {
        configurable: true,
        value: {
          speaking: false,
          speak: (u: { text: string }) => (w.__spoken as string[]).push(u.text),
          cancel: () => {},
        },
      });
    },
    { mode, phrase },
  );
}

test("opens on the text box and the doctors, with Talk hidden where speech is unavailable", async ({
  page,
}) => {
  await fakeSpeech(page, "none");
  await page.goto(`/book/${clinic.slug}`);
  await expect(page.getByLabel("or type here")).toBeVisible();
  await expect(page.getByText("Dr Skin Expert")).toBeVisible();
  // each doctor shows the specialty from the catalog
  await expect(page.locator("li", { hasText: "Dr Skin Expert" })).toContainText(
    /dermatolog/i,
  );
  await expect(page.locator("li", { hasText: "Dr Test One" })).toContainText(
    "Dentist",
  );
  await expect(page.getByText("Dr Test One")).toBeVisible();
  await expect(page.getByRole("button", { name: /Talk to Maya/ })).toHaveCount(
    0,
  );
  await expect(
    page.getByRole("link", { name: "Book without chat" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Ask Maya" })).toHaveCount(0);
});

test("typing a need shows Maya's reply, naming the dermatology doctor", async ({
  page,
}) => {
  await fakeSpeech(page, "none");
  const sent = await stubChat(page);
  await page.goto(`/book/${clinic.slug}`);
  await page.getByLabel("or type here").fill("I have a skin rash");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByText(REPLY)).toBeVisible();
  expect(sent).toEqual(["I have a skin rash"]);
});

test("Talk turns a spoken phrase into a message and speaks the reply", async ({
  page,
}) => {
  await fakeSpeech(page, "phrase");
  const sent = await stubChat(page);
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("button", { name: /Talk to Maya/ }).click();
  await expect(page.getByText(REPLY)).toBeVisible();
  expect(sent).toEqual(["I have a skin rash"]);
  await expect
    .poll(() =>
      page.evaluate(
        () => (window as unknown as { __spoken: string[] }).__spoken,
      ),
    )
    .toEqual([REPLY]);
});

test("a typed message is not spoken aloud", async ({ page }) => {
  await fakeSpeech(page, "phrase");
  await stubChat(page);
  await page.goto(`/book/${clinic.slug}`);
  await page.getByLabel("or type here").fill("I have a skin rash");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByText(REPLY)).toBeVisible();
  expect(
    await page.evaluate(
      () => (window as unknown as { __spoken: string[] }).__spoken,
    ),
  ).toEqual([]);
});

test("a blocked microphone gives a friendly message and typing still works", async ({
  page,
}) => {
  await fakeSpeech(page, "denied");
  await stubChat(page);
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("button", { name: /Talk to Maya/ }).click();
  await expect(page.getByText(/can't use your microphone/)).toBeVisible();
  await page.getByLabel("or type here").fill("I have a skin rash");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByText(REPLY)).toBeVisible();
});

test("Book without chat opens the form flow", async ({ page }) => {
  await fakeSpeech(page, "none");
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("link", { name: "Book without chat" }).click();
  await expect(
    page.getByRole("heading", { name: "What do you need?" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /Dental Consultation/ }),
  ).toBeVisible();
});

test("Ask Maya stays available on the form flow but not on the Talk page", async ({
  page,
}) => {
  await fakeSpeech(page, "none");
  await page.goto(`/book/${clinic.slug}?form=1`);
  await expect(page.getByRole("button", { name: "Ask Maya" })).toBeVisible();
  await page.getByRole("button", { name: "Ask Maya" }).click();
  await expect(page.getByRole("dialog", { name: /Chat with/ })).toBeVisible();
});

test("hearing nothing shows a hint and typing still works", async ({
  page,
}) => {
  await fakeSpeech(page, "silent");
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("button", { name: /Talk to Maya/ }).click();
  await expect(page.getByText(/did not hear anything/)).toBeVisible();
  await expect(page.getByLabel("or type here")).toBeEnabled();
});
