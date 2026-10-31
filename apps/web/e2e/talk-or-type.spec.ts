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
  mode: "phrase" | "denied" | "silent" | "manual" | "none",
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
        aborted = false;
        constructor() {
          (w.__recs as unknown[]).push(this);
        }
        start() {
          if (w.__failNext) {
            w.__failNext = false;
            throw new Error("start failed");
          }
          if (mode === "manual") return; // the test fires the events itself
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
          this.aborted = true;
          if (mode !== "manual") this.onend?.();
        }
      }
      w.__recs = [] as unknown[];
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

type Rec = { aborted: boolean; onstart: () => void; onend: () => void };
const recs = (page: Page) =>
  page.evaluate(
    () => (window as unknown as { __recs: unknown[] }).__recs.length,
  );
const fire = (page: Page, i: number, event: "onstart" | "onend") =>
  page.evaluate(
    ([i, event]) =>
      (window as unknown as { __recs: Rec[] }).__recs[i as number][
        event as "onstart"
      ](),
    [i, event] as const,
  );
const result = (page: Page, i: number, text: string) =>
  page.evaluate(
    ([i, text]) => {
      const rec = (
        window as unknown as { __recs: { onresult: (e: unknown) => void }[] }
      ).__recs[i as number];
      const alt = { transcript: text, confidence: 1 };
      rec.onresult({
        resultIndex: 0,
        results: Object.assign([Object.assign([alt], { isFinal: true })], {
          length: 1,
        }),
      });
    },
    [i, text] as const,
  );
const aborted = (page: Page, i: number) =>
  page.evaluate(
    (i) => (window as unknown as { __recs: Rec[] }).__recs[i].aborted,
    i,
  );

test("a stale end from a stopped listener does not break the next one", async ({
  page,
}) => {
  await fakeSpeech(page, "manual");
  await page.goto(`/book/${clinic.slug}`);
  const talk = page.getByRole("button", { name: /Talk to Maya|Listening/ });
  await talk.click();
  await fire(page, 0, "onstart");
  await expect(talk).toHaveAttribute("aria-pressed", "true");
  await talk.click(); // stop
  await expect(talk).toHaveAttribute("aria-pressed", "false");
  await talk.click(); // start again before the first instance's end arrives
  await fire(page, 1, "onstart");
  await expect(talk).toHaveAttribute("aria-pressed", "true");
  await fire(page, 0, "onend"); // the stale end
  await expect(talk).toHaveAttribute("aria-pressed", "true");
  await talk.click(); // the new instance's stop still works
  expect(await aborted(page, 1)).toBe(true);
  await expect(talk).toHaveAttribute("aria-pressed", "false");
});

test("a failed start leaves no stop handle behind", async ({ page }) => {
  await fakeSpeech(page, "manual");
  await page.addInitScript(
    () => ((window as unknown as { __failNext: boolean }).__failNext = true),
  );
  await page.goto(`/book/${clinic.slug}`);
  const talk = page.getByRole("button", { name: /Talk to Maya|Listening/ });
  await talk.click();
  await expect(page.getByText(/Voice isn.t working/)).toBeVisible();
  await talk.click(); // one tap starts normally
  await fire(page, 1, "onstart");
  await expect(talk).toHaveAttribute("aria-pressed", "true");
});

test("a second tap before the microphone starts stops it instead of starting another", async ({
  page,
}) => {
  await fakeSpeech(page, "manual");
  await page.goto(`/book/${clinic.slug}`);
  const talk = page.getByRole("button", { name: /Talk to Maya|Listening/ });
  await talk.click();
  await talk.click();
  expect(await recs(page)).toBe(1);
  expect(await aborted(page, 0)).toBe(true);
});

test("typing while Maya is speaking ends the speaking status", async ({
  page,
}) => {
  await fakeSpeech(page, "phrase");
  await stubChat(page);
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("button", { name: /Talk to Maya/ }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Maya is speaking" }),
  ).toBeVisible();
  await page.getByLabel("or type here").fill("x");
  await expect(page.getByText("Maya is speaking")).toHaveCount(0);
});

test("a voice result while a reply is in flight shows a hint, keeps the draft, and clears when the reply arrives", async ({
  page,
}) => {
  await fakeSpeech(page, "manual");
  await page.route("**/public/*/chat", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.fulfill({
      json: { reply: REPLY, conversation_token: "tok-1", status: "ai" },
    });
  });
  await page.goto(`/book/${clinic.slug}`);
  await page.getByRole("button", { name: /Talk to Maya/ }).click();
  await fire(page, 0, "onstart");
  await result(page, 0, "first");
  await page.getByLabel("or type here").fill("typed draft");
  await result(page, 0, "second");
  await expect(page.getByText("Maya is still answering")).toBeVisible();
  await expect(page.getByLabel("or type here")).toHaveValue("typed draft");
  await expect(page.getByText(REPLY)).toBeVisible();
  await expect(page.getByText("Maya is still answering")).toHaveCount(0);
});

for (const [label, size] of [
  ["desktop", { width: 1280, height: 800 }],
  ["phone", { width: 390, height: 700 }],
] as const) {
  test(`a long chat scrolls inside the window with the composer pinned at the bottom (${label})`, async ({
    page,
  }) => {
    test.setTimeout(90_000);
    await page.setViewportSize(size);
    await fakeSpeech(page, "none");
    let n = 0;
    await page.route("**/public/*/chat", async (route) => {
      n += 1;
      const reply =
        `Reply number ${n}. ` +
        "Here is some long advice about your visit and the doctors. ".repeat(6);
      await route.fulfill({
        json: { reply, conversation_token: "tok-1", status: "ai" },
      });
    });
    await page.goto(`/book/${clinic.slug}`);
    const box = page.getByLabel("or type here");
    for (let i = 1; i <= 8; i++) {
      await box.fill(`message ${i}`);
      await box.press("Enter");
      await expect(page.getByText(`Reply number ${i}.`)).toBeVisible();
    }
    const log = page.getByRole("log");
    // (1) the text box and (2) the newest reply are in view
    await expect(box).toBeInViewport();
    await expect(page.getByText("Reply number 8.")).toBeInViewport();
    // (3) the list scrolls inside the window and sits at the bottom
    const m = await log.evaluate((el) => ({
      scrollable: el.scrollHeight > el.clientHeight,
      atBottom: el.scrollHeight - el.scrollTop - el.clientHeight <= 2,
    }));
    expect(m).toEqual({ scrollable: true, atBottom: true });
    // (4) the composer is below the last message, and the page has no sideways scroll
    const last = (await page.getByText("Reply number 8.").boundingBox())!;
    const field = (await box.boundingBox())!;
    expect(field.y).toBeGreaterThan(last.y + last.height - 1);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      ),
    ).toBeLessThanOrEqual(0);

    // scrolling up to read is not undone until something new arrives
    await log.evaluate((el) => (el.scrollTop = 0));
    await page.waitForTimeout(300);
    expect(await log.evaluate((el) => el.scrollTop)).toBe(0);
    await box.fill("one more");
    await box.press("Enter");
    await expect(page.getByText("Reply number 9.")).toBeInViewport();
  });
}

test("a stored long thread opens scrolled to the newest message, also after a reload", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 700 });
  await fakeSpeech(page, "none");
  const lines = Array.from({ length: 12 }, (_, i) => ({
    id: `l${i}`,
    from: i % 2 === 0 ? "me" : "maya",
    text:
      `Stored message ${i + 1}. ` +
      "Some words to make this line wrap. ".repeat(5),
  }));
  await page.addInitScript(
    ([key, saved]) => {
      if (!sessionStorage.getItem(key)) sessionStorage.setItem(key, saved);
    },
    [
      `maya:${clinic.slug}`,
      JSON.stringify({ token: "tok-1", human: false, lines }),
    ],
  );
  for (const visit of ["load", "reload"]) {
    if (visit === "load") await page.goto(`/book/${clinic.slug}`);
    else await page.reload();
    await expect(page.getByText("Stored message 12.")).toBeInViewport();
    const log = page.getByRole("log");
    const atBottom = await log.evaluate((el) => ({
      scrollable: el.scrollHeight > el.clientHeight,
      bottom: el.scrollHeight - el.scrollTop - el.clientHeight <= 2,
    }));
    expect(atBottom).toEqual({ scrollable: true, bottom: true });
  }
});
