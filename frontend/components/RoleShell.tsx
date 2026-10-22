"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Logo } from "@/components/Logo";
import { authApi, clearSession } from "@/lib/api";

type NavItem = { href: string; label: string };

export function RoleShell({ children, nav, role }: { children: React.ReactNode; nav: NavItem[]; role: "carrier" | "vendor" }) {
  const pathname = usePathname();
  const router = useRouter();

  async function logout() {
    try { await authApi.logout(role); } catch { /* ignore */ }
    clearSession(role);
    router.push(`/${role}/login`);
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="flex items-center justify-between px-6 py-4 border-b border-ink-700">
        <div className="flex items-center gap-8">
          <Logo size={28} />
          <nav className="hidden md:flex items-center gap-1 flex-wrap">
            {nav.map((n) => (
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
          <button onClick={logout} className="text-sm text-white/50 hover:text-white">
            Log out
          </button>
        </div>
      </header>
      <main className="flex-1 px-6 py-6 max-w-6xl w-full mx-auto">{children}</main>
    </div>
  );
}
