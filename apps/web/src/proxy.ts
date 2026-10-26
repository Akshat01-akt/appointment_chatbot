import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Optimistic redirect only: it checks that a session cookie exists, not that it is valid.
// The API remains the authority and the dashboard re-checks the session on load.
export function proxy(request: NextRequest) {
  if (!request.cookies.has("session")) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(login);
  }
  return NextResponse.next();
}

export const config = {
  matcher: "/dashboard/:path*",
};
