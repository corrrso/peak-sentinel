"use client";

import type { RuptureScenario } from "../types";

function arrivalLabel(seconds: number | null | undefined): string {
  if (seconds == null) return "not reached";
  if (seconds === 0) return "immediate";
  if (seconds < 60) return `${seconds}s`;
  return `${Math.round(seconds / 60)} min`;
}

function simLabel(seconds: number | null | undefined): string {
  if (seconds == null) return "\u2014";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min`;
  return `${(seconds / 3600).toFixed(1)} h`;
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <>
      <span className="text-gray-500">{k}</span>
      <span className="text-right text-gray-200">{v}</span>
    </>
  );
}

export default function RuptureRecap({
  scenario,
}: {
  scenario: RuptureScenario | null;
}) {
  if (!scenario) return null;

  const pressure = scenario.variant_label
    ? scenario.variant_label
    : scenario.pressure_barg
      ? `${scenario.pressure_barg} barg (published)`
      : "published";
  const frac = scenario.mass_released_fraction;
  const released = `${scenario.released_t.toFixed(0)} t at up to ${scenario.peak_rate_kgs.toFixed(0)} kg/s`;
  const receptorName =
    scenario.scenario === "arrowe_park_test" ? "the hospital" : "the village";

  return (
    <div className="bg-black/80 backdrop-blur-sm border border-white/10 rounded-lg p-4 shadow-lg shadow-black/50 text-[11px] leading-relaxed text-gray-300">
      <h3 className="text-accent text-xs font-bold uppercase tracking-wider mb-2">
        {scenario.scenario_label}
      </h3>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Scenario
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row k="Failure" v={scenario.mode_label} />
        <Row k="Wind" v={scenario.weather_label} />
        <Row k="Pressure" v={pressure} />
        <Row
          k="Crater"
          v={
            scenario.source_patch_m
              ? `${scenario.source_patch_m} \u00d7 ${scenario.source_patch_m} m (assumed)`
              : "\u2014"
          }
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Footprint (peak concentration)
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row k="4% (dangerous)" v={`${scenario.area_4pct_km2.toFixed(2)} km\u00b2`} />
        <Row
          k="7% (life-threatening)"
          v={`${scenario.area_7pct_km2.toFixed(2)} km\u00b2`}
        />
        <Row
          k="10% (potentially fatal)"
          v={`${scenario.area_10pct_km2.toFixed(2)} km\u00b2`}
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Impact
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row k="Reach" v={`${(scenario.max_extent_m / 1000).toFixed(1)} km downwind`} />
        <Row
          k={`At ${receptorName}`}
          v={`${arrivalLabel(scenario.receptor_arrival_s)}${
            scenario.receptor_max_pct != null
              ? `, peak ${scenario.receptor_max_pct.toFixed(0)}% CO\u2082`
              : ""
          }`}
        />
      </div>

      <p className="text-gray-500 uppercase text-[10px] tracking-wider mb-0.5">
        Release
      </p>
      <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 mb-2">
        <Row k="Rate" v={released} />
        {frac != null && <Row k="Vented" v={`${Math.round(frac * 100)}% of inventory`} />}
        {scenario.release_temp_c != null && (
          <Row k="Exit temp" v={`${scenario.release_temp_c.toFixed(0)} \u00b0C`} />
        )}
        <Row k="Simulated" v={simLabel(scenario.sim_s)} />
      </div>

      <div className="border-t border-white/10 pt-2 mt-2 text-gray-200 text-xs">
        <p className="font-bold uppercase tracking-wider text-gray-200 mb-1">
          Note
        </p>
        <p>
          Treat these as rough estimates. We ran{" "}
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
          but the crater size and the rate at which the pipe empties are still
          our own assumptions. No independent engineer has checked our numbers
          yet. The shaded area shows the highest concentration each place ever
          reached, not the cloud at a single moment.
        </p>
      </div>
    </div>
  );
}
