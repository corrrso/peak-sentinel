"use client";

import { useEffect, useState } from "react";
import type { RoutePoint } from "../hooks/useRuptureRoute";

/** The per-point report written by rupture_route_batch.py. */
interface RouteReport {
  footprint_area_km2: Record<string, number>;
  max_extent_m: number;
  source_meta: {
    mode: string;
    model: string;
    q_peak_kgs: number;
    inventory_kg: number;
    total_released_kg: number;
    release_temp_k: number;
    t_95_s: number;
  };
  weather: string;
  assumptions: {
    pressure_barg: number;
    bore_m: number;
    segment_length_m: number;
    valve_closure_s: number;
  };
  resolution: {
    source_patch_m: number;
    sim_s: number;
    mass_released_fraction: number;
  };
  averaged_temperature_c: number;
}

function modeLabel(mode: string): string {
  return mode === "puncture"
    ? "Puncture (100 mm hole)"
    : "Full break (pipe severed)";
}

function weatherLabel(weather: string): string {
  if (weather === "f2") return "Calm night, 2 m/s from the west";
  if (weather === "sw4") return "South-westerly, 4 m/s";
  if (weather === "d5") return "Neutral, 5 m/s from the west";
  return weather;
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <>
      <span className="text-gray-500">{k}</span>
      <span className="text-right text-gray-200">{v}</span>
    </>
  );
}

/**
 * Recap for a route-wide rupture point selected by clicking the corridor.
 * Fetches the point's report so it can show the same fields as the curated
 * scenario recap: failure mode, wind, pressure, crater, footprint, release.
 */
export default function RouteRuptureRecap({ point }: { point: RoutePoint }) {
  const [report, setReport] = useState<RouteReport | null>(null);

  useEffect(() => {
    let cancelled = false;
    setReport(null);
    (async () => {
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/rupture_route/${point.id}_report.json`,
        );
        if (!response.ok) throw new Error(String(response.status));
        const json = (await response.json()) as RouteReport;
        if (!cancelled) setReport(json);
      } catch {
        if (!cancelled) setReport(null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [point.id]);

  const area4 = report?.footprint_area_km2?.["4.0"] ?? point.area_4pct_km2;
  const reach = report?.max_extent_m ?? point.max_extent_m;

  return (
    <div className="bg-black/80 backdrop-blur-sm border border-white/10 rounded-lg p-4 shadow-lg shadow-black/50 text-[11px] leading-relaxed text-gray-300">
      <h3 className="text-accent text-xs font-bold uppercase tracking-wider mb-2">
        Nearest rupture point
      </h3>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Point {point.id}
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row
          k="Failure"
          v={report ? modeLabel(report.source_meta.mode) : "Full break (pipe severed)"}
        />
        <Row
          k="Wind"
          v={report ? weatherLabel(report.weather) : "Calm night, 2 m/s from the west"}
        />
        <Row
          k="Pressure"
          v={report ? `${report.assumptions.pressure_barg} barg` : "40 barg"}
        />
        <Row
          k="Crater"
          v={
            report
              ? `${report.resolution.source_patch_m} \u00d7 ${report.resolution.source_patch_m} m (assumed)`
              : "50 \u00d7 50 m (assumed)"
          }
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Footprint (peak concentration)
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row
          k="4% (dangerous)"
          v={area4 != null ? `${area4.toFixed(2)} km\u00b2` : "\u2014"}
        />
        <Row
          k="7% (life-threatening)"
          v={
            report?.footprint_area_km2?.["7.0"] != null
              ? `${report.footprint_area_km2["7.0"].toFixed(2)} km\u00b2`
              : "\u2014"
          }
        />
        <Row
          k="10% (potentially fatal)"
          v={
            report?.footprint_area_km2?.["10.0"] != null
              ? `${report.footprint_area_km2["10.0"].toFixed(2)} km\u00b2`
              : "\u2014"
          }
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Impact
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row
          k="Reach"
          v={reach != null ? `${(reach / 1000).toFixed(1)} km downwind` : "\u2014"}
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Release
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row
          k="Rate"
          v={
            report
              ? `${(report.source_meta.total_released_kg / 1000).toFixed(0)} t at up to ${report.source_meta.q_peak_kgs.toFixed(0)} kg/s`
              : "\u2014"
          }
        />
        {report?.resolution.mass_released_fraction != null && (
          <Row
            k="Vented"
            v={`${Math.round(report.resolution.mass_released_fraction * 100)}% of inventory`}
          />
        )}
        {report?.source_meta.release_temp_k != null && (
          <Row
            k="Exit temp"
            v={`${(report.source_meta.release_temp_k - 273.15).toFixed(0)} \u00b0C`}
          />
        )}
        {report?.resolution.sim_s != null && (
          <Row k="Simulated" v={`${(report.resolution.sim_s / 3600).toFixed(1)} h`} />
        )}
      </div>

      <div className="border-t border-white/10 pt-2 mt-2 text-gray-200 text-xs">
        <p className="font-bold uppercase tracking-wider text-gray-200 mb-1">
          Note
        </p>
        <p>
          A rough estimate. We ran{" "}
          <a
            className="underline text-accent hover:text-yellow-300"
            href="https://doi.org/10.1016/j.cageo.2007.12.017"
            target="_blank"
            rel="noopener noreferrer"
          >
            TWODEE-2.3
          </a>
          , a peer-reviewed dense-gas model. The operating pressure and the
          isolation distances come from Peak Cluster&apos;s November 2026 map,
          but the crater size is still our own assumption because it has not
          been published. The shaded area shows the highest concentration each
          place ever reached, not the cloud at a single moment.
        </p>
      </div>
    </div>
  );
}
