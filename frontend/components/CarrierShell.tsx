"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { authApi, clearSession } from "@/lib/api";

const NAV = [
  { href: "/carrier/dashboard", label: "Load Board" },
  { href: "/carrier/trip-planner", label: "Trip Planner" },
  { href: "/carrier/advisor", label: "AI Advisor" },
  { href: "/carrier/fuel", label: "Fuel Prices" },
  { href: "/carrier/booked", label: "My Loads" },
];

export function CarrierShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  async function logout() {
    try {
      await authApi.logout("carrier");
    } catch {
      /* ignore */
    }
    clearSession("carrier");
    router.push("/carrier/login");
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="flex items-center justify-between px-6 py-4 border-b border-ink-700">
        <div className="flex items-center gap-8">
          <Logo size={28} />
          <nav className="hidden md:flex items-center gap-1 flex-wrap">
            {NAV.map((n) => (
              <Link
                key={n.href}
                href={n.href}
                className={`px-3 py-2 rounded-lg text-sm font-medium whitespace-nowrap ${
                  pathname === n.href ? "bg-amber/10 text-amber" : "text-white/60 hover:text-white"
                }`}
              >
                {n.label}
              </Link>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-4">
          <ThemeToggle />
          <button onClick={logout} className="text-sm text-white/50 hover:text-white">
            Log out
          </button>
        </div>
      </header>
      <main className="flex-1 px-6 py-6 max-w-6xl w-full mx-auto">{children}</main>
    </div>
  );
}
