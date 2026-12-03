"use client";

import { useState, useCallback, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import dynamic from "next/dynamic";
import LayerPanel from "./components/LayerPanel";
import ViewModeSwitch, { type ViewMode } from "./components/ViewModeSwitch";
import PostcodeLookup from "./components/PostcodeLookup";
import RiskCard from "./components/RiskCard";
import StreetViewModal from "./components/StreetViewModal";
import type { ClickedFeature } from "./components/Map";
import { visibleProperties } from "./components/map-layers";
import type { LayerVisibility, PostcodeData } from "./types";
import { usePostcodeIndex } from "./hooks/usePostcodeIndex";
import { useStreetViewHotspots } from "./hooks/useStreetViewHotspots";
import { useRuptureScenarios } from "./hooks/useRuptureScenarios";
import { useRuptureRoute, type RoutePoint } from "./hooks/useRuptureRoute";
import RupturePicker from "./components/RupturePicker";
import RuptureRecap from "./components/RuptureRecap";
import RouteRuptureRecap from "./components/RouteRuptureRecap";
import MobileBottomSheet from "./components/MobileBottomSheet";
import MobileLayerButton from "./components/MobileLayerButton";

const Map = dynamic(() => import("./components/Map"), { ssr: false });

// Two clean starting points for the map. Property mode starts with the
// project boundary, AGIs and BVSs, construction areas and property values; the
// other layers are available from the panel. Rupture mode clears the point
// markers and fills so the cloud is actually visible over the basemap.
const PROPERTY_PRESET: LayerVisibility = {
  corridor: true,
  buffers: false,
  construction: true,
  heritage: false,
  environmental: false,
  visual: false,
  safety: false,
  schools: false,
  property: true,
  infrastructure: true,
  gas: false,
  rupture: false,
};

const RUPTURE_PRESET: LayerVisibility = {
  corridor: true,
  buffers: false,
  construction: false,
  heritage: false,
  infrastructure: true,
  gas: false,
  environmental: false,
  visual: false,
  safety: false,
  schools: false,
  property: false,
  rupture: true,
};

function HomeContent() {
  const searchParams = useSearchParams();
  const urlPostcode = searchParams.get("postcode");
  const { lookup } = usePostcodeIndex();
  const { getHotspot } = useStreetViewHotspots();

  const [layers, setLayers] = useState<LayerVisibility>(PROPERTY_PRESET);

  const [viewMode, setViewMode] = useState<ViewMode>("property");

  const { scenarios: ruptureScenarios, defaultId: defaultRuptureId } =
    useRuptureScenarios();
  const [ruptureId, setRuptureId] = useState<string | null>(null);
  const activeRuptureId = ruptureId ?? defaultRuptureId;
  const activeRuptureScenario =
    ruptureScenarios.find((s) => s.id === activeRuptureId) ?? null;

  // Route-wide rupture points: clicking the corridor snaps to the nearest
  // pre-computed point and shows its footprint in place of the picker's.
  const { findNearest } = useRuptureRoute();
  const [routeRupture, setRouteRupture] = useState<RoutePoint | null>(null);
  // Only frame a footprint once the user has actually chosen one. Entering
  // rupture mode leaves the current view alone.
  const [frameRupture, setFrameRupture] = useState(false);

  const [flyToTarget, setFlyToTarget] = useState<{
    longitude: number;
    latitude: number;
  } | null>(null);

  const [riskResult, setRiskResult] = useState<{
    postcode: string;
    data: PostcodeData;
  } | null>(null);

  const [clickedFeature, setClickedFeature] = useState<ClickedFeature | null>(
    null,
  );
  const [sheetExpanded, setSheetExpanded] = useState(true);
  const [selectedAgi, setSelectedAgi] = useState<string | null>(null);

  const toggleLayer = useCallback((key: keyof LayerVisibility) => {
    setLayers((previous) => ({ ...previous, [key]: !previous[key] }));
  }, []);

  const applyMode = useCallback((mode: ViewMode) => {
    setViewMode(mode);
    setLayers(mode === "rupture" ? { ...RUPTURE_PRESET } : { ...PROPERTY_PRESET });
    if (mode === "rupture") {
      // The postcode risk card belongs to property mode; clear it so the
      // rupture recap owns the right-hand slot.
      setRiskResult(null);
      setClickedFeature(null);
      setFrameRupture(false); // entering mode must not move the map
    } else {
      setRouteRupture(null); // route footprint belongs to rupture mode
    }
  }, []);

  const handlePostcodeResult = useCallback(
    (postcode: string, data: PostcodeData) => {
      setRiskResult({ postcode, data });
      setClickedFeature(null);
      setSheetExpanded(true);
    },
    [],
  );

  const handleFlyTo = useCallback(
    (coords: { longitude: number; latitude: number }) => {
      setFlyToTarget(coords);
      setTimeout(() => setFlyToTarget(null), 100);
    },
    [],
  );

  const handleFeatureClick = useCallback((feature: ClickedFeature | null) => {
    setClickedFeature(feature);
    setSheetExpanded(true);
  }, []);

  const handlePostcodeClick = useCallback(
    (postcode: string, coords: { longitude: number; latitude: number }) => {
      const result = lookup(postcode);
      if (result) {
        setRiskResult({ postcode: result.postcode, data: result.data });
        setClickedFeature(null);
        setFlyToTarget({
          longitude: coords.longitude,
          latitude: coords.latitude,
        });
        setTimeout(() => setFlyToTarget(null), 100);
      }
    },
    [lookup],
  );

  const handleAgiClick = useCallback(
    (agiName: string): boolean => {
      if (getHotspot(agiName)) {
        setSelectedAgi(agiName);
        setClickedFeature(null);
        return true; // consumed — open modal
      }
      return false; // not consumed — fall through to generic feature handler
    },
    [getHotspot],
  );

  const handleCorridorClick = useCallback(
    (lng: number, lat: number) => {
      const nearest = findNearest(lng, lat);
      if (nearest) {
        setRouteRupture(nearest);
        setClickedFeature(null);
        setFrameRupture(true);
      }
    },
    [findNearest],
  );

  // Picking a curated scenario is a deliberate choice, so frame it.
  const handleScenarioSelect = useCallback((id: string) => {
    setRuptureId(id);
    // A route point picked by clicking the map would otherwise keep taking
    // precedence, so choosing a curated scenario has to clear it.
    setRouteRupture(null);
    setFrameRupture(true);
  }, []);


  return (
    <div className="flex flex-col flex-1">
      <div className="relative flex-1 overflow-hidden">
        <div className="absolute inset-0">
          <Map
            layers={layers}
            ruptureScenarioId={layers.rupture ? activeRuptureId : null}
            routeRuptureId={layers.rupture ? routeRupture?.id ?? null : null}
            flyToTarget={flyToTarget}
            highlightLocation={
              riskResult
                ? {
                    longitude: riskResult.data.lon,
                    latitude: riskResult.data.lat,
                    label: riskResult.postcode,
                  }
                : null
            }
            onFeatureClick={handleFeatureClick}
            onPostcodeClick={handlePostcodeClick}
            onAgiClick={handleAgiClick}
            onCorridorClick={layers.rupture ? handleCorridorClick : undefined}
            frameRupture={frameRupture}
          />
        </div>

        {/* Postcode search — full-width on mobile, positioned on desktop.
            Hidden in rupture mode, which owns the screen. */}
        <div className="absolute top-2 left-2 right-2 md:top-3 md:left-1/2 md:-translate-x-1/2 md:w-[28rem] z-20">
          {!layers.rupture && (
            <div className="bg-black/85 backdrop-blur-sm border border-accent/30 rounded-lg p-3 md:p-5 shadow-lg shadow-black/50">
              <PostcodeLookup
                onResult={handlePostcodeResult}
                onFlyTo={handleFlyTo}
                initialPostcode={urlPostcode}
              />
            </div>
          )}
          {/* Mobile: mode switch and layers. In property mode they sit under
              the search card; in rupture mode they are the top controls. The
              right padding keeps them clear of the map's zoom buttons. */}
          <div className="md:hidden flex items-center gap-2 mt-2 pr-12">
            <div className="flex-1">
              <ViewModeSwitch mode={viewMode} onChange={applyMode} />
            </div>
            <MobileLayerButton layers={layers} onToggle={toggleLayer} />
          </div>
        </div>

        {/* Rupture-mode hint banner */}
        {layers.rupture && (
          <div className="absolute top-16 md:top-3 left-1/2 -translate-x-1/2 z-10 w-[calc(100%-1.5rem)] max-w-xl">
            <div className="bg-black/85 backdrop-blur-sm border border-accent/30 rounded-lg px-4 py-2.5 text-center shadow-lg shadow-black/50">
              <p className="text-xs md:text-sm text-gray-200 leading-snug">
                Click anywhere on the map to snap to the nearest rupture
                simulation. On the left panel, you&apos;ll find curated
                scenarios for specific locations.
              </p>
            </div>
          </div>
        )}

        {/* Desktop: layers top-left */}
        <div className="hidden md:flex absolute top-3 left-3 z-10 w-56 flex-col gap-3">
          <div className="bg-black/80 backdrop-blur-sm border border-white/10 rounded-lg p-3">
            <ViewModeSwitch mode={viewMode} onChange={applyMode} />
            {!layers.rupture && (
              <div className="mt-3">
                <LayerPanel layers={layers} onToggle={toggleLayer} />
              </div>
            )}
          </div>
          {layers.rupture && ruptureScenarios.length > 0 && (
            <div className="bg-black/80 backdrop-blur-sm border border-white/10 rounded-lg p-3 max-h-[65vh] overflow-y-auto">
              <RupturePicker
                scenarios={ruptureScenarios}
                selectedId={activeRuptureId}
                onSelect={handleScenarioSelect}
              />
            </div>
          )}
        </div>

        {!layers.rupture && riskResult && (
          <div className="hidden md:block absolute z-10 top-20 right-3 w-96">
            <RiskCard
              postcode={riskResult.postcode}
              data={riskResult.data}
              onClose={() => setRiskResult(null)}
            />
          </div>
        )}

        {!riskResult && clickedFeature && (
          <div className="hidden md:block absolute z-10 top-20 right-3 w-80">
            <div className="bg-black/90 backdrop-blur-sm border border-white/10 rounded-lg p-4 shadow-lg shadow-black/50">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <span
                    className="inline-block w-3 h-3 rounded-full"
                    style={{ backgroundColor: clickedFeature.color }}
                  />
                  <span className="text-white font-bold text-sm">
                    {clickedFeature.layerLabel}
                  </span>
                </div>
                <button
                  onClick={() => setClickedFeature(null)}
                  className="text-gray-500 hover:text-white text-sm"
                >
                  &times;
                </button>
              </div>
              {clickedFeature.detail && (
                <p className="text-xs text-gray-300 leading-relaxed mb-3">
                  {clickedFeature.detail}
                </p>
              )}
              <div className="text-sm text-gray-300 space-y-1">
                {visibleProperties(clickedFeature)
                  .slice(0, 8)
                  .map(([key, value]) => (
                    <div key={key} className="flex justify-between gap-2">
                      <span className="text-gray-500 capitalize">
                        {key.replaceAll("_", " ")}
                      </span>
                      <span className="text-white text-right">
                        {String(value)}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          </div>
        )}

        {/* Rupture recap card, in the slot the postcode risk card uses. In
            rupture mode that card is not shown, so the recap lives here. A
            clicked corridor point takes precedence over the picker. */}
        {layers.rupture && !clickedFeature && routeRupture && (
          <div className="hidden md:block absolute z-10 top-28 right-3 w-96">
            <RouteRuptureRecap point={routeRupture} />
          </div>
        )}

        {layers.rupture && !clickedFeature && !routeRupture && activeRuptureScenario && (
          <div className="hidden md:block absolute z-10 top-28 right-3 w-96">
            <RuptureRecap scenario={activeRuptureScenario} />
          </div>
        )}

        {/* Mobile: rupture picker and recap in a bottom sheet */}
        {layers.rupture && ruptureScenarios.length > 0 && (
          <div
            className="md:hidden absolute bottom-0 left-0 right-0 z-40 bg-black/95 backdrop-blur-sm border-t border-accent/30 rounded-t-2xl overflow-y-auto"
            style={{ maxHeight: "40vh" }}
          >
            <div className="p-3">
              <RupturePicker
                scenarios={ruptureScenarios}
                selectedId={activeRuptureId}
                onSelect={handleScenarioSelect}
              />
              {routeRupture ? (
                <div className="border-t border-white/10 mt-3 pt-3">
                  <RouteRuptureRecap point={routeRupture} />
                </div>
              ) : activeRuptureScenario ? (
                <div className="border-t border-white/10 mt-3 pt-3">
                  <RuptureRecap scenario={activeRuptureScenario} />
                </div>
              ) : null}
            </div>
          </div>
        )}

        {/* Mobile: bottom sheet for risk/feature info */}
        <div className="md:hidden">
          <MobileBottomSheet
            riskResult={riskResult}
            clickedFeature={clickedFeature}
            expanded={sheetExpanded}
            onToggleExpand={() => setSheetExpanded(!sheetExpanded)}
            onCloseRisk={() => setRiskResult(null)}
            onCloseFeature={() => setClickedFeature(null)}
          />
        </div>

      </div>

      {selectedAgi && (() => {
        const hotspot = getHotspot(selectedAgi);
        return hotspot ? (
          <StreetViewModal
            hotspot={hotspot}
            onClose={() => setSelectedAgi(null)}
          />
        ) : null;
      })()}
    </div>
  );
}

export default function Home() {
  return (
    <Suspense>
      <HomeContent />
    </Suspense>
  );
}
