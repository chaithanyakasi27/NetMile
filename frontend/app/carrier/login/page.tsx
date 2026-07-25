"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Logo } from "@/components/Logo";
import { authApi, setSession, ApiError } from "@/lib/api";

export default function CarrierLogin() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await authApi.login(email, password);
      if (res.user.role !== "carrier") {
        setError("This login is for carrier accounts. Use the vendor login instead.");
        return;
      }
      setSession("carrier", res.accessToken, res.refreshToken);
      router.push("/carrier/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center px-6">
      <div className="w-full max-w-sm">
        <div className="flex justify-center mb-8">
          <Logo />
        </div>
        <div className="card p-8 shadow-glow">
          <h1 className="text-xl font-bold mb-1 font-heading">Carrier Login</h1>
          <p className="text-white/50 text-sm mb-6">Access live loads and your booked trips.</p>
          <form onSubmit={onSubmit} className="space-y-4">
            <input
              type="email"
              required
              placeholder="Email"
              className="input-field"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <input
              type="password"
              required
              placeholder="Password"
              className="input-field"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            {error && <p className="text-red-400 text-sm">{error}</p>}
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? "Signing in…" : "Sign in"}
            </button>
          </form>
          <p className="text-white/50 text-sm mt-6 text-center">
            New carrier?{" "}
            <Link href="/carrier/register" className="text-amber hover:underline">
              Create an account
            </Link>
          </p>
        </div>
        <p className="text-center text-xs text-white/30 mt-6">
          Shipping freight instead?{" "}
          <Link href="/vendor/login" className="hover:text-white/60">
            Go to vendor login
          </Link>
        </p>
      </div>
    </main>
  );
}
