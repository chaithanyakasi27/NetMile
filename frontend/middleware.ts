// ════════════════════════════════════════════════════════════════
// Route guard: /carrier/* requires netmile_carrier_access cookie,
// /vendor/* requires netmile_vendor_access cookie. Each role has its
// own cookie namespace, so a carrier session never unlocks vendor
// routes and vice versa — they are fully separate logins.
// ════════════════════════════════════════════════════════════════
import { NextRequest, NextResponse } from "next/server";

const PUBLIC_PATHS = ["/login", "/register"]; // relative suffix, checked per-role below

export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;

  const isCarrier = pathname.startsWith("/carrier");
  const isVendor = pathname.startsWith("/vendor");
  if (!isCarrier && !isVendor) return NextResponse.next();

  const role = isCarrier ? "carrier" : "vendor";
  const isPublic = PUBLIC_PATHS.some((p) => pathname === `/${role}${p}`);
  if (isPublic) return NextResponse.next();

  const token = req.cookies.get(`netmile_${role}_access`);
  if (!token) {
    const loginUrl = new URL(`/${role}/login`, req.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/carrier/:path*", "/vendor/:path*"],
};
