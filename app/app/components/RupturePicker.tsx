"use client";

import { useEffect, useState } from "react";
import type { RuptureScenario } from "../types";

interface RupturePickerProps {
  scenarios: RuptureScenario[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

/** Worst affected population first. */
function byImpact(a: RuptureScenario, b: RuptureScenario): number {
  return b.postcodes_in_cloud - a.postcodes_in_cloud;
}

export default function RupturePicker({
  scenarios,
  selectedId,
  onSelect,
}: RupturePickerProps) {
  // Group by location, then order the locations by their worst affected
  // population so the settlement at most risk reads first.
  const byLocation = new Map<string, RuptureScenario[]>();
  for (const s of scenarios) {
    const list = byLocation.get(s.scenario) ?? [];
    list.push(s);
    byLocation.set(s.scenario, list);
  }
  const locations = [...byLocation.entries()]
    .map(([key, list]) => ({
      key,
      label: list[0].scenario_label,
      base: list.filter((s) => !s.variant).toSorted(byImpact),
      variants: list.filter((s) => s.variant).toSorted(byImpact),
    }))
    .toSorted((a, b) => a.label.localeCompare(b.label));

  // Accordion state: the location holding the current selection stays open.
  const [open, setOpen] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!selectedId) return;
    const s = scenarios.find((x) => x.id === selectedId);
    if (!s) return;
    setOpen((prev) => {
      if (prev.has(s.scenario)) return prev;
      const next = new Set(prev);
      next.add(s.scenario);
      return next;
    });
  }, [selectedId, scenarios]);

  const toggle = (key: string) => {
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const renderOption = (s: RuptureScenario) => {
    const isActive = s.id === selectedId;
    const label = s.variant_label ?? s.mode_label;
    return (
      <button
        key={s.id}
        onClick={() => onSelect(s.id)}
        className={`flex flex-col items-start gap-0.5 px-2 py-1.5 rounded text-xs w-full text-left transition-all ${
          isActive
            ? "bg-white/10 text-white"
            : "bg-transparent text-gray-500 hover:text-gray-300"
        }`}
      >
        <span className="font-medium">{label}</span>
        <span className="text-[10px] text-gray-400">{s.weather_label}</span>
        <span className="text-[10px] text-gray-400">
          {s.area_4pct_km2.toFixed(2)} km²
        </span>
      </button>
    );
  };

  return (
    <div className="flex flex-col gap-1">
      <h3 className="text-accent text-xs font-bold uppercase tracking-wider mb-1">
        Rupture scenario
      </h3>

      {locations.map((loc) => {
        const isOpen = open.has(loc.key);
        return (
          <div key={loc.key}>
            <button
              type="button"
              onClick={() => toggle(loc.key)}
              aria-expanded={isOpen}
              className="flex items-center gap-1.5 w-full px-2 py-1.5 rounded text-xs text-left transition-colors hover:bg-white/5"
            >
              <span className="text-gray-500 text-[10px] w-2">
                {isOpen ? "\u25BE" : "\u25B8"}
              </span>
              <span className="font-semibold text-gray-200 flex-1">
                {loc.label}
              </span>
            </button>
            {isOpen && (
              <div className="flex flex-col gap-0.5">
                {loc.base.map((s) => renderOption(s))}
                {loc.variants.length > 0 && (
                  <>
                    <p className="text-[10px] uppercase tracking-wider text-gray-500 mt-2 px-2">
                      Pressure sensitivity
                    </p>
                    {loc.variants.map((s) => renderOption(s))}
                  </>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
