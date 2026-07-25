"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Logo } from "@/components/Logo";
import { authApi, setSession, ApiError } from "@/lib/api";

export default function CarrierRegister() {
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "", phone: "" });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function update(k: string, v: string) {
    setForm((f) => ({ ...f, [k]: v }));
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await authApi.register("carrier", form);
      setSession("carrier", res.accessToken, res.refreshToken);
      router.push("/carrier/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center px-6 py-12">
      <div className="w-full max-w-sm">
        <div className="flex justify-center mb-8">
          <Logo />
        </div>
        <div className="card p-8 shadow-glow">
          <h1 className="text-xl font-bold mb-1 font-heading">Create Carrier Account</h1>
          <p className="text-white/50 text-sm mb-6">Start booking loads in minutes.</p>
          <form onSubmit={onSubmit} className="space-y-4">
            <input required placeholder="Full name" className="input-field" value={form.name} onChange={(e) => update("name", e.target.value)} />
            <input required type="email" placeholder="Email" className="input-field" value={form.email} onChange={(e) => update("email", e.target.value)} />
            <input placeholder="Phone (optional)" className="input-field" value={form.phone} onChange={(e) => update("phone", e.target.value)} />
            <input required type="password" placeholder="Password" className="input-field" value={form.password} onChange={(e) => update("password", e.target.value)} />
            {error && <p className="text-red-400 text-sm">{error}</p>}
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? "Creating account…" : "Create account"}
            </button>
          </form>
          <p className="text-white/50 text-sm mt-6 text-center">
            Already have an account?{" "}
            <Link href="/carrier/login" className="text-amber hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
