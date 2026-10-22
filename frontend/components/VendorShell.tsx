"use client";
import { RoleShell } from "@/components/RoleShell";

const NAV = [
  { href: "/vendor/dashboard", label: "My Loads" },
  { href: "/vendor/post", label: "Post a Load" },
  { href: "/vendor/rate-check", label: "Rate Check" },
  { href: "/vendor/carriers", label: "Carriers" },
  { href: "/vendor/analytics", label: "Analytics" },
];

export function VendorShell({ children }: { children: React.ReactNode }) {
  return <RoleShell nav={NAV} role="vendor">{children}</RoleShell>;
}
