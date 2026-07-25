// ════════════════════════════════════════════════════════════════
// Subscribes to the backend's existing /ws broadcast (loads_tick,
// markets_tick, fleet_tick, fuel_tick) and calls onTick whenever a
// message of the given type(s) arrives — used to auto-refresh the
// load board without polling or manual search.
// ════════════════════════════════════════════════════════════════
import { useEffect, useRef } from "react";
import { API_BASE_URL } from "./api";

type TickType = "loads_tick" | "markets_tick" | "fleet_tick" | "fuel_tick" | "connected";

export function useLiveFeed(types: TickType[], onTick: (type: TickType, payload: any) => void) {
  const onTickRef = useRef(onTick);
  onTickRef.current = onTick;

  useEffect(() => {
    const wsUrl = API_BASE_URL.replace(/^http/, "ws") + "/ws";
    let ws: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let closedByUs = false;

    function connect() {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (types.includes(msg.type)) onTickRef.current(msg.type, msg.payload);
        } catch {
          /* ignore malformed frame */
        }
      };
      ws.onclose = () => {
        if (!closedByUs) retryTimer = setTimeout(connect, 4000);
      };
      ws.onerror = () => ws?.close();
    }

    connect();
    return () => {
      closedByUs = true;
      if (retryTimer) clearTimeout(retryTimer);
      ws?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [types.join(",")]);
}
