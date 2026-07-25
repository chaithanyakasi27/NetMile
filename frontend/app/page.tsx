import Link from "next/link";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function Home() {
  return (
    <main className="min-h-screen flex flex-col">
      <header className="flex items-center justify-between px-6 md:px-12 py-6">
        <Logo />
        <div className="flex items-center gap-6">
          <nav className="hidden md:flex items-center gap-6 text-sm text-white/70">
            <a href="#how-it-works" className="hover:text-white">How it works</a>
            <a href="#roles" className="hover:text-white">For carriers &amp; shippers</a>
          </nav>
          <ThemeToggle />
        </div>
      </header>

      <section className="flex-1 flex flex-col items-center justify-center text-center px-6 py-16">
        <span className="inline-flex items-center gap-2 text-xs font-semibold tracking-wide text-amber bg-amber/10 border border-amber/30 rounded-full px-3 py-1 mb-6">
          <span className="live-dot" /> LIVE LOAD BOARD — updates in real time
        </span>
        <h1 className="text-4xl md:text-6xl font-bold tracking-tight max-w-3xl font-heading">
          Freight matching that moves as fast as your trucks.
        </h1>
        <p className="text-white/60 max-w-xl mt-5 text-lg">
          NetMile pairs carriers with the freight worth hauling, and shippers with the carriers worth trusting —
          backed by live market data, not stale spreadsheets.
        </p>
      </section>

      <section id="roles" className="px-6 md:px-12 pb-20">
        <div className="grid md:grid-cols-2 gap-6 max-w-4xl mx-auto">
          <RoleCard
            title="I'm a Carrier"
            desc="Search live loads, see your true net-per-mile, and book in one tap."
            href="/carrier/login"
            cta="Carrier Login"
          />
          <RoleCard
            title="I'm a Vendor / Shipper"
            desc="Post loads, track coverage probability, and analyze your lane spend."
            href="/vendor/login"
            cta="Vendor Login"
          />
        </div>
      </section>

      <footer className="text-center text-xs text-white/30 pb-8">
        © {new Date().getFullYear()} NetMile. All rights reserved.
      </footer>
    </main>
  );
}

function RoleCard({ title, desc, href, cta }: { title: string; desc: string; href: string; cta: string }) {
  return (
    <div className="card p-8 flex flex-col hover:border-amber/50 transition-colors shadow-glow">
      <h2 className="text-2xl font-bold mb-2 font-heading">{title}</h2>
      <p className="text-white/60 mb-6 flex-1">{desc}</p>
      <Link href={href} className="btn-primary text-center">
        {cta}
      </Link>
    </div>
  );
}
