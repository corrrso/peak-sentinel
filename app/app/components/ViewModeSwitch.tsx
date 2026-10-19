"use client";

export type ViewMode = "property" | "rupture";

const OPTIONS: { value: ViewMode; label: string; hint: string }[] = [
  {
    value: "property",
    label: "Property",
    hint: "House prices, schools and local impacts",
  },
  {
    value: "rupture",
    label: "Rupture",
    hint: "The CO\u2082 cloud after a full-bore rupture",
  },
];

export default function ViewModeSwitch({
  mode,
  onChange,
}: {
  mode: ViewMode;
  onChange: (mode: ViewMode) => void;
}) {
  return (
    <div className="flex rounded-lg overflow-hidden border border-white/20">
      {OPTIONS.map((o) => (
        <button
          key={o.value}
          type="button"
          title={o.hint}
          onClick={() => onChange(o.value)}
          className={`flex-1 px-3 py-2 text-xs font-bold transition-colors ${
            mode === o.value
              ? "bg-accent text-black"
              : "bg-black/50 text-gray-400 hover:text-gray-200"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
