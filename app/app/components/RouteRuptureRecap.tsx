import type { RoutePoint } from "../hooks/useRuptureRoute";

/**
 * Recap for a route-wide rupture point selected by clicking the corridor.
 * These points are all full-bore, worst-case weather, so the recap is smaller
 * than the per-scenario one: reach, area, and the standard caveats.
 */
export default function RouteRuptureRecap({ point }: { point: RoutePoint }) {
  return (
    <div className="bg-black/80 backdrop-blur-sm border border-white/10 rounded-lg p-4 shadow-lg shadow-black/50 text-[11px] leading-relaxed text-gray-300">
      <h3 className="text-white font-bold text-sm mb-1">Nearest rupture point</h3>
      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-2">
        {point.id} · full break, calm night
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <div className="text-gray-500">Reach</div>
        <div className="text-white text-right">
          {point.max_extent_m != null
            ? `${(point.max_extent_m / 1000).toFixed(1)} km downwind`
            : "\u2014"}
        </div>
        <div className="text-gray-500">4% area</div>
        <div className="text-white text-right">
          {point.area_4pct_km2 != null
            ? `${point.area_4pct_km2.toFixed(2)} km\u00b2`
            : "\u2014"}
        </div>
      </div>
      <div className="border-t border-white/10 pt-2 mt-2 text-gray-200 text-xs">
        <p className="font-bold uppercase tracking-wider text-gray-200 mb-1">
          Note
        </p>
        <p>
          A rough estimate. We ran TWODEE-2.3 but had to estimate the pressure,
          valve spacing and crater size ourselves, because Peak Cluster has not
          published them. The shaded area shows the highest concentration each
          place ever reached, not the cloud at one moment.
        </p>
      </div>
    </div>
  );
}
