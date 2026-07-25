"use client";
import { useEffect, useRef } from "react";
import "leaflet/dist/leaflet.css";

const ROUTE_COLORS = ["#378ADD", "#EF9F27", "#7F77DD", "#1D9E75"];

export function RouteMap({
  originLat,
  originLng,
  destLat,
  destLng,
  routes,
  routeLabels,
  routeDurations,
  selectedIndex = 0,
  onSelectRoute,
  originLabel,
  destLabel,
}: {
  originLat?: number;
  originLng?: number;
  destLat?: number;
  destLng?: number;
  routes?: [number, number][][]; // one polyline per route alternative, [lat, lng][]
  routeLabels?: string[]; // e.g. "Recommended", "Alt route 1" — shown as a pill on the map
  routeDurations?: number[]; // hours, shown alongside the label
  selectedIndex?: number;
  onSelectRoute?: (index: number) => void;
  originLabel: string;
  destLabel: string;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const onSelectRef = useRef(onSelectRoute);
  onSelectRef.current = onSelectRoute;

  useEffect(() => {
    if (!containerRef.current || originLat == null || destLat == null) return;
    let cancelled = false;

    import("leaflet").then((L) => {
      if (cancelled || !containerRef.current) return;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }

      const map = L.map(containerRef.current, { zoomControl: true, attributionControl: true });
      mapRef.current = map;

      L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
        attribution: '© OpenStreetMap © CARTO',
        maxZoom: 19,
      }).addTo(map);

      const paths: [number, number][][] =
        routes && routes.length > 0
          ? routes
          : [[
              [originLat, originLng!],
              [destLat, destLng!],
            ]];

      // Draw unselected routes first, selected route last, so its line
      // and click target always sit on top of the others.
      const order = paths.map((_, i) => i).sort((a, b) => (a === selectedIndex ? 1 : b === selectedIndex ? -1 : 0));
      order.forEach((i) => {
        const path = paths[i];
        const isSelected = i === selectedIndex;
        const line = L.polyline(path, {
          color: ROUTE_COLORS[i % ROUTE_COLORS.length],
          weight: isSelected ? 5 : 3,
          opacity: isSelected ? 1 : 0.45,
        }).addTo(map);
        if (paths.length > 1 && onSelectRef.current) {
          line.on("mouseover", () => line.setStyle({ opacity: 0.85 }));
          line.on("mouseout", () => line.setStyle({ opacity: i === selectedIndex ? 1 : 0.45 }));
          line.on("click", (e: any) => {
            L.DomEvent.stopPropagation(e);
            onSelectRef.current?.(i);
          });
          (line.getElement?.() as HTMLElement | undefined)?.style &&
            ((line.getElement() as HTMLElement).style.cursor = "pointer");
        }

        // On-map badge at the route's midpoint — shows which route this is
        // (Recommended / Alt route 1 / ...) and its travel time, so you
        // don't have to cross-reference the list below to tell lines apart.
        if (paths.length > 1) {
          const label = routeLabels?.[i];
          const duration = routeDurations?.[i];
          if (label) {
            const mid = path[Math.floor(path.length / 2)];
            const color = ROUTE_COLORS[i % ROUTE_COLORS.length];
            const durationText =
              duration != null ? `${Math.floor(duration)}h ${Math.round((duration % 1) * 60)}m` : "";
            const badge = L.divIcon({
              className: "",
              html: `<div style="display:flex;align-items:center;gap:5px;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap;color:#fff;background:${color};opacity:${isSelected ? 1 : 0.55};box-shadow:0 1px 3px rgba(0,0,0,0.5);cursor:${onSelectRef.current ? "pointer" : "default"};transform:translate(-50%,-50%);">${label}${durationText ? ` · ${durationText}` : ""}</div>`,
              iconSize: [0, 0],
            });
            const marker = L.marker(mid, { icon: badge, interactive: !!onSelectRef.current, zIndexOffset: isSelected ? 1000 : 0 }).addTo(map);
            if (onSelectRef.current) {
              marker.on("click", (e: any) => {
                L.DomEvent.stopPropagation(e);
                onSelectRef.current?.(i);
              });
            }
          }
        }
      });

      L.circleMarker([originLat, originLng!], {
        radius: 7,
        color: "#639922",
        fillColor: "#639922",
        fillOpacity: 1,
      })
        .addTo(map)
        .bindTooltip(originLabel, { permanent: false });

      L.circleMarker([destLat, destLng!], {
        radius: 7,
        color: "#E24B4A",
        fillColor: "#E24B4A",
        fillOpacity: 1,
      })
        .addTo(map)
        .bindTooltip(destLabel, { permanent: false });

      const bounds = L.latLngBounds(paths.flat());
      map.fitBounds(bounds, { padding: [24, 24] });
    });

    return () => {
      cancelled = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, [originLat, originLng, destLat, destLng, routes, routeLabels, routeDurations, selectedIndex, originLabel, destLabel]);

  if (originLat == null || destLat == null) {
    return (
      <div className="bg-ink-800 rounded-xl h-48 flex items-center justify-center text-white/30 text-sm">
        No coordinates on file for this load
      </div>
    );
  }

  const routeCount = routes?.length ?? 0;

  return (
    <div className="relative">
      <div ref={containerRef} className="rounded-xl h-48 w-full" style={{ background: "#1c1c1e" }} />
      {routeCount > 1 && (
        <div
          className="absolute top-2 left-2 z-[1000] px-2.5 py-1 rounded-full text-xs font-semibold"
          style={{ background: "rgba(0,0,0,0.65)", color: "#fff" }}
        >
          {routeCount} routes
        </div>
      )}
    </div>
  );
}

export { ROUTE_COLORS };
