"use client";
import { useEffect, useState } from "react";
import { VendorShell } from "@/components/VendorShell";
import { vendorApi, ApiError } from "@/lib/api";
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
} from "recharts";

const COLORS = ["#f59e0b", "#10b981", "#3b82f6", "#8b5cf6", "#ef4444"];

export default function VendorAnalytics() {
  const [lane, setLane] = useState<any>(null);
  const [spend, setSpend] = useState<any>(null);
  const [forecast, setForecast] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      vendorApi.laneAnalytics(),
      vendorApi.spendAnalytics(),
      vendorApi.forecast(),
    ])
      .then(([l, s, f]) => {
        setLane(l);
        setSpend(s);
        setForecast(f);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load analytics."));
  }, []);

  return (
    <VendorShell>
      <h1 className="text-2xl font-bold mb-6 font-heading">Analytics</h1>
      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}

      <div className="grid md:grid-cols-2 gap-4 mb-4">
        <div className="card p-6">
          <h2 className="font-semibold mb-1 font-heading">Lane Rate Trend</h2>
          <p className="text-xs text-white/40 mb-4">Average rate per mile over time</p>
          {lane?.laneData ? (
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={lane.laneData}>
                <XAxis dataKey="m" tick={{ fill: "#888", fontSize: 11 }} />
                <YAxis tick={{ fill: "#888", fontSize: 11 }} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                  labelStyle={{ color: "#fff" }}
                />
                <Line type="monotone" dataKey="rate" stroke="#f59e0b" strokeWidth={2} dot={{ fill: "#f59e0b", r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : <p className="text-white/40 text-sm">Loading…</p>}
          {lane?.summary && (
            <div className="grid grid-cols-4 gap-2 mt-4 text-center text-xs">
              <div><span className="text-amber font-semibold">${lane.summary.avgRate6mo}</span><br /><span className="text-white/40">Avg rate</span></div>
              <div><span className="text-amber font-semibold">{lane.summary.rateTrend}</span><br /><span className="text-white/40">Trend</span></div>
              <div><span className="text-amber font-semibold">{lane.summary.avgVolume}</span><br /><span className="text-white/40">Avg vol</span></div>
              <div><span className="text-amber font-semibold">{lane.summary.peakMonth}</span><br /><span className="text-white/40">Peak</span></div>
            </div>
          )}
        </div>

        <div className="card p-6">
          <h2 className="font-semibold mb-1 font-heading">Load Volume</h2>
          <p className="text-xs text-white/40 mb-4">Number of loads per month</p>
          {lane?.laneData ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={lane.laneData}>
                <XAxis dataKey="m" tick={{ fill: "#888", fontSize: 11 }} />
                <YAxis tick={{ fill: "#888", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                  labelStyle={{ color: "#fff" }}
                />
                <Bar dataKey="vol" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <p className="text-white/40 text-sm">Loading…</p>}
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-4 mb-4">
        <div className="card p-6">
          <h2 className="font-semibold mb-1 font-heading">Monthly Spend</h2>
          <p className="text-xs text-white/40 mb-4">Total spend per month</p>
          {spend?.spendData ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={spend.spendData}>
                <XAxis dataKey="m" tick={{ fill: "#888", fontSize: 11 }} />
                <YAxis tick={{ fill: "#888", fontSize: 11 }} tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                <Tooltip
                  contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                  labelStyle={{ color: "#fff" }}
                  formatter={(v: number) => [`$${v.toLocaleString()}`, "Spend"]}
                />
                <Bar dataKey="v" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <p className="text-white/40 text-sm">Loading…</p>}
          {spend?.summary && (
            <div className="grid grid-cols-4 gap-2 mt-4 text-center text-xs">
              <div><span className="text-amber font-semibold">${(spend.summary.totalSpend6mo / 1000).toFixed(0)}k</span><br /><span className="text-white/40">Total</span></div>
              <div><span className="text-amber font-semibold">${spend.summary.avgPerLoad}</span><br /><span className="text-white/40">Per load</span></div>
              <div><span className="text-amber font-semibold">{spend.summary.vsMarketRate}</span><br /><span className="text-white/40">vs market</span></div>
              <div><span className="text-amber font-semibold">{spend.summary.loadsMoved}</span><br /><span className="text-white/40">Loads</span></div>
            </div>
          )}
        </div>

        <div className="card p-6">
          <h2 className="font-semibold mb-1 font-heading">Equipment Mix</h2>
          <p className="text-xs text-white/40 mb-4">Spend by equipment type</p>
          {spend?.equipmentSpend ? (
            <div className="flex items-center gap-4">
              <ResponsiveContainer width="50%" height={180}>
                <PieChart>
                  <Pie data={spend.equipmentSpend} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70} innerRadius={40}>
                    {spend.equipmentSpend.map((_: any, i: number) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-2 text-xs">
                {spend.equipmentSpend.map((e: any, i: number) => (
                  <div key={e.name} className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                    <span className="text-white/60">{e.name}</span>
                    <span className="text-white font-medium">{e.value}%</span>
                  </div>
                ))}
              </div>
            </div>
          ) : <p className="text-white/40 text-sm">Loading…</p>}
        </div>
      </div>

      {forecast && (
        <div className="card p-6">
          <h2 className="font-semibold mb-1 font-heading">Rate Forecast</h2>
          <p className="text-xs text-white/40 mb-4">4-week forward rate prediction</p>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={forecast.forecast}>
              <XAxis dataKey="w" tick={{ fill: "#888", fontSize: 11 }} />
              <YAxis tick={{ fill: "#888", fontSize: 11 }} domain={["auto", "auto"]} />
              <Tooltip
                contentStyle={{ background: "#111", border: "1px solid #333", borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: "#fff" }}
              />
              <Line type="monotone" dataKey="actual" stroke="#10b981" strokeWidth={2} dot={{ fill: "#10b981", r: 3 }} name="Actual" connectNulls />
              <Line type="monotone" dataKey="forecast" stroke="#f59e0b" strokeWidth={2} strokeDasharray="4 4" dot={{ fill: "#f59e0b", r: 3 }} name="Forecast" connectNulls />
            </LineChart>
          </ResponsiveContainer>
          {forecast.summary && (
            <div className="grid grid-cols-4 gap-2 mt-4 text-center text-xs">
              <div><span className="text-amber font-semibold">${forecast.summary.currentAvgRate}</span><br /><span className="text-white/40">Current</span></div>
              <div><span className="text-amber font-semibold">${forecast.summary.predictedPeak}</span><br /><span className="text-white/40">Peak</span></div>
              <div><span className="text-amber font-semibold">{forecast.summary.direction}</span><br /><span className="text-white/40">Direction</span></div>
              <div><span className="text-amber font-semibold">{forecast.summary.modelConfidence}%</span><br /><span className="text-white/40">Confidence</span></div>
            </div>
          )}
        </div>
      )}
    </VendorShell>
  );
}
