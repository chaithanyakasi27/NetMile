// ════════════════════════════════════════════════════════════════
// Central API client — talks to the existing FastAPI backend.
// Set NEXT_PUBLIC_API_URL in .env.local (defaults to localhost:4000).
// Carrier and vendor sessions use SEPARATE cookie namespaces so a
// carrier login never grants vendor access and vice versa.
// ════════════════════════════════════════════════════════════════
import Cookies from "js-cookie";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:4000";

export type Role = "carrier" | "vendor";

const TOKEN_COOKIE = (role: Role) => `netmile_${role}_access`;
const REFRESH_COOKIE = (role: Role) => `netmile_${role}_refresh`;

export function getToken(role: Role): string | undefined {
  return Cookies.get(TOKEN_COOKIE(role));
}

export function setSession(role: Role, accessToken: string, refreshToken: string) {
  // 1 day for access, 30 for refresh — matches backend defaults.
  Cookies.set(TOKEN_COOKIE(role), accessToken, { expires: 1, sameSite: "lax" });
  Cookies.set(REFRESH_COOKIE(role), refreshToken, { expires: 30, sameSite: "lax" });
}

export function clearSession(role: Role) {
  Cookies.remove(TOKEN_COOKIE(role));
  Cookies.remove(REFRESH_COOKIE(role));
}

export function isLoggedIn(role: Role): boolean {
  return !!getToken(role);
}

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function doFetch(role: Role | null, path: string, opts: { method?: string; body?: unknown }) {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (role) {
    const token = getToken(role);
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }
  return fetch(`${API_BASE_URL}${path}`, {
    method: opts.method || "GET",
    headers,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
}

// Access tokens expire after 15 minutes. Rather than surface "Unauthorized"
// mid-session, try the 30-day refresh token once and replay the request.
const refreshInFlight: Partial<Record<Role, Promise<boolean>>> = {};

async function refreshSession(role: Role): Promise<boolean> {
  if (refreshInFlight[role]) return refreshInFlight[role]!;
  const refreshToken = Cookies.get(REFRESH_COOKIE(role));
  if (!refreshToken) return false;

  const task = (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refreshToken }),
      });
      if (!res.ok) {
        clearSession(role);
        return false;
      }
      const data = await res.json();
      Cookies.set(TOKEN_COOKIE(role), data.accessToken, { expires: 1, sameSite: "lax" });
      return true;
    } catch {
      return false;
    }
  })();

  refreshInFlight[role] = task;
  const ok = await task;
  delete refreshInFlight[role];
  return ok;
}

async function request<T>(
  role: Role | null,
  path: string,
  opts: { method?: string; body?: unknown } = {}
): Promise<T> {
  let res: Response;
  try {
    res = await doFetch(role, path, opts);
  } catch {
    throw new ApiError(`Can't reach the NetMile server at ${API_BASE_URL}. Is it running?`, 0);
  }

  if (res.status === 401 && role) {
    const refreshed = await refreshSession(role);
    if (refreshed) {
      try {
        res = await doFetch(role, path, opts);
      } catch {
        throw new ApiError(`Can't reach the NetMile server at ${API_BASE_URL}. Is it running?`, 0);
      }
    }
  }

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = j.detail || detail;
    } catch {
      /* ignore */
    }
    if (res.status === 401) detail = "Your session expired — please log in again.";
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// ── Auth ──────────────────────────────────────────────────────────
export const authApi = {
  register: (role: Role, body: Record<string, unknown>) =>
    request<{ user: any; accessToken: string; refreshToken: string }>(null, "/api/auth/register", {
      method: "POST",
      body: { ...body, role },
    }),
  login: (email: string, password: string) =>
    request<{ user: any; accessToken: string; refreshToken: string }>(null, "/api/auth/login", {
      method: "POST",
      body: { email, password },
    }),
  me: (role: Role) => request<{ user: any }>(role, "/api/auth/me"),
  logout: (role: Role) => request<void>(role, "/api/auth/logout", { method: "POST" }),
};

// ── Carrier ───────────────────────────────────────────────────────
export const carrierApi = {
  searchLoads: (origin: string, equipment: string, costs: unknown, limit = 20) =>
    request<{ loads: any[] }>(
      "carrier",
      `/api/carrier/loads/search?origin=${encodeURIComponent(origin)}&equipment=${encodeURIComponent(
        equipment
      )}&costs=${encodeURIComponent(JSON.stringify(costs))}&limit=${limit}`
    ),
  markets: () => request<{ markets: any[] }>("carrier", "/api/carrier/markets"),
  reloadPredictionFor: (destCity: string) =>
    request<any>("carrier", `/api/carrier/reload-prediction?destCity=${encodeURIComponent(destCity)}`),
  bookLoad: (loadId: string, costs: unknown, dateOverride?: { pickupDate?: string; deliveryDeadline?: string }) =>
    request("carrier", `/api/carrier/loads/${loadId}/book`, {
      method: "POST",
      body: { costs, ...dateOverride },
    }),
  cancelLoad: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/cancel`, { method: "POST" }),
  bookedLoads: () => request<{ loads: any[] }>("carrier", "/api/carrier/loads/booked"),
  loadDetail: (loadId: string) => request<any>("carrier", `/api/carrier/loads/${loadId}`),
  startTrip: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/start-trip`, { method: "POST" }),
  startLoading: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/start-loading`, { method: "POST" }),
  arrive: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/arrive`, { method: "POST" }),
  startUnloading: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/start-unloading`, { method: "POST" }),
  markDelivered: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/deliver`, { method: "POST" }),
  tripStatus: (loadId: string) => request<any>("carrier", `/api/carrier/loads/${loadId}/trip`),
  startBreak: (loadId: string, reason: string) =>
    request("carrier", `/api/carrier/loads/${loadId}/break/start`, { method: "POST", body: { reason } }),
  endBreak: (loadId: string) => request("carrier", `/api/carrier/loads/${loadId}/break/end`, { method: "POST" }),
};

// ── AI ────────────────────────────────────────────────────────────
export const aiApi = {
  advisorHistory: () => request<{ messages: any[] }>("carrier", "/api/ai/advisor/history"),
  advisorMessage: (message: string, origin: string, equipment: string) =>
    request<{ reply: string; messages: any[] }>("carrier", "/api/ai/advisor/message", {
      method: "POST",
      body: { message, origin, equipment },
    }),
  rateRecommendation: (payload: {
    origin: string;
    dest: string;
    miles: number;
    equipment: string;
    weightLbs: number;
    pickupDate: string;
  }) =>
    request<{ recommendation: string; market: any }>("vendor", "/api/ai/rate-recommendation", {
      method: "POST",
      body: payload,
    }),
};

// ── Live data (fleet + fuel) ────────────────────────────────────────
export const liveApi = {
  fuel: () => request<{ national: any; byRegion: any[] }>("carrier", "/api/live/fuel"),
};

// ── Vendor ────────────────────────────────────────────────────────
export const vendorApi = {
  postLoad: (payload: Record<string, unknown>) =>
    request("vendor", "/api/vendor/loads", { method: "POST", body: payload }),
  myLoads: () => request<{ loads: any[] }>("vendor", "/api/vendor/loads/mine"),
  carriers: () => request<{ carriers: any[] }>("vendor", "/api/vendor/carriers"),
  laneAnalytics: () => request<any>("vendor", "/api/vendor/lane-analytics"),
  spendAnalytics: () => request<any>("vendor", "/api/vendor/spend-analytics"),
  forecast: () => request<any>("vendor", "/api/vendor/forecast"),
  coverageProbability: (dest: string, equipment: string, rate: number, miles: number) =>
    request<any>(
      "vendor",
      `/api/vendor/coverage-probability?dest=${encodeURIComponent(dest)}&equipment=${encodeURIComponent(
        equipment
      )}&rate=${rate}&miles=${miles}`
    ),
  loadRequests: () => request<{ requests: any[] }>("vendor", "/api/vendor/loads/requests"),
  approveRequest: (loadId: string, carrierId: string) =>
    request("vendor", `/api/vendor/loads/${loadId}/approve/${carrierId}`, { method: "POST" }),
  rejectRequest: (loadId: string, carrierId: string) =>
    request("vendor", `/api/vendor/loads/${loadId}/reject/${carrierId}`, { method: "POST" }),
  inviteCarrier: (carrierId: string) =>
    request("vendor", `/api/vendor/carriers/${carrierId}/invite`, { method: "POST" }),
};

export const health = () => request<{ status: string; dataSource?: string }>(null, "/health");

export { ApiError };
