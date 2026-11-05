// Web push through Firebase Cloud Messaging. Everything here is optional: with no Firebase settings
// (`NEXT_PUBLIC_FIREBASE_*`) or a browser that cannot do push, `pushState()` says so and the
// callers simply do not show a button. The in-app bell works either way.

import { initializeApp, getApps } from "firebase/app";
import { getMessaging, getToken, isSupported, onMessage } from "firebase/messaging";

const config = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY ?? "",
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN ?? "",
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID ?? "",
  storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET ?? "",
  messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID ?? "",
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID ?? "",
};
const vapidKey = process.env.NEXT_PUBLIC_FIREBASE_VAPID_KEY ?? "";

export type PushState = "unconfigured" | "unsupported" | "blocked" | "off" | "on";

const configured = () => Boolean(config.apiKey && config.projectId && config.appId && vapidKey);

/** Is push possible here, and is it already on for this browser? */
export async function pushState(): Promise<PushState> {
  if (!configured()) return "unconfigured";
  if (typeof window === "undefined" || !("Notification" in window) || !("serviceWorker" in navigator)) return "unsupported";
  if (!(await isSupported().catch(() => false))) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  return Notification.permission === "granted" ? "on" : "off";
}

function messaging() {
  const app = getApps()[0] ?? initializeApp(config);
  return getMessaging(app);
}

async function registerWorker() {
  // The worker cannot read this page's env, so the (public) web config travels in its address.
  const query = new URLSearchParams(config).toString();
  return navigator.serviceWorker.register(`/firebase-messaging-sw.js?${query}`);
}

/** Asks permission (must follow a click) and returns this browser's push token, or null if refused. */
export async function enablePush(): Promise<string | null> {
  if ((await pushState()) === "unconfigured") return null;
  const permission = await Notification.requestPermission();
  if (permission !== "granted") return null;
  const registration = await registerWorker();
  return getToken(messaging(), { vapidKey, serviceWorkerRegistration: registration });
}

let inFlight: Promise<string | null> | null = null;

/** The token of an already-allowed browser, to re-register after a login. Concurrent callers share one request. */
export function currentToken(): Promise<string | null> {
  inFlight ??= (async () => {
    if ((await pushState()) !== "on") return null;
    const registration = await registerWorker();
    return getToken(messaging(), { vapidKey, serviceWorkerRegistration: registration });
  })().finally(() => {
    inFlight = null;
  });
  return inFlight;
}

/** Messages that arrive while the page is open (the browser shows none by itself). */
export function onForegroundMessage(handler: (title: string, body: string, link: string) => void): () => void {
  if (!configured() || typeof window === "undefined") return () => {};
  try {
    return onMessage(messaging(), (payload) =>
      handler(payload.notification?.title ?? "", payload.notification?.body ?? "", payload.data?.link ?? ""),
    );
  } catch {
    return () => {};
  }
}
