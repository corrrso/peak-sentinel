"use client";

import type { LayerVisibility } from "../types";

const LAYER_CONFIG = [
  { key: "corridor" as const, label: "Project Boundary", color: "#FF4500" },
  { key: "infrastructure" as const, label: "AGIs & BVS", color: "#FF4500" },
  { key: "construction" as const, label: "Construction Areas", color: "#FB923C" },
  { key: "buffers" as const, label: "Buffer Zones", color: "#FDC700" },
  { key: "environmental" as const, label: "Protected Sites", color: "#22C55E" },
  { key: "heritage" as const, label: "Cultural Heritage", color: "#C084FC" },
  { key: "visual" as const, label: "Visual Impact", color: "#A855F7" },
  { key: "safety" as const, label: "CO\u2082 Sinks", color: "#DC2626" },
  // Rupture CO2 Cloud is deliberately absent from the layer list. It is
  // controlled by the Property/Rupture mode switch instead, which clears the
  // point markers and fills so the cloud is actually visible.
  { key: "schools" as const, label: "Schools", color: "#FBBF24" },
  { key: "property" as const, label: "Property Values", color: "#3B82F6" },
];

interface LayerPanelProps {
  layers: LayerVisibility;
  onToggle: (key: keyof LayerVisibility) => void;
}

export default function LayerPanel({ layers, onToggle }: LayerPanelProps) {
  // Enabled layers first, each group keeping the order above. Toggling a layer
  // moves it between the two groups.
  const ordered = [
    ...LAYER_CONFIG.filter(({ key }) => layers[key]),
    ...LAYER_CONFIG.filter(({ key }) => !layers[key]),
  ];

  return (
    <div className="flex flex-col gap-1">
      <h3 className="text-accent text-xs font-bold uppercase tracking-wider mb-1">
        Layers
      </h3>
      {ordered.map(({ key, label, color }) => (
        <button
          key={key}
          onClick={() => onToggle(key)}
          className={`flex items-center gap-2 px-2 py-1.5 rounded text-xs transition-all ${
            layers[key]
              ? "bg-white/10 text-white"
              : "bg-transparent text-gray-500 hover:text-gray-300"
          }`}
        >
          <span
            className="w-3 h-3 rounded-sm flex-shrink-0"
            style={{
              backgroundColor: layers[key] ? color : "transparent",
              border: `2px solid ${color}`,
              opacity: layers[key] ? 1 : 0.4,
            }}
          />
          {label}
        </button>
      ))}
    </div>
  );
}
