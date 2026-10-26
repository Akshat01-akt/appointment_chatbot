/** Where to go after login/registration. Only same-site paths are allowed. */
export function safeNext(value: string | null, fallback = "/dashboard"): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return fallback;
  try {
    const parsed = new URL(value, "http://placeholder.invalid");
    return parsed.origin === "http://placeholder.invalid" ? value : fallback;
  } catch {
    return fallback;
  }
}
