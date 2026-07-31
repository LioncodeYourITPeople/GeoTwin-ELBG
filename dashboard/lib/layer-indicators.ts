/** Human-readable metadata for Sentinel environmental indicators. */

export type IndicatorLegendStop = {
  color: string;
  label: string;
  tLabel: string;
};

export type IndicatorMeta = {
  id: string;
  label: string;
  shortLabel: string;
  source: string;
  unit: string;
  description: string;
  interpretation: string;
  tLabel: string;
  tShortLabel?: string;
  tDesc: string;
  tInterpretation: string;
  legendStops: IndicatorLegendStop[];
};

export const INDICATOR_META: Record<string, IndicatorMeta> = {
  ndvi: {
    id: "ndvi",
    label: "Vegetation index (NDVI)",
    shortLabel: "NDVI",
    source: "Sentinel-2",
    unit: "index (0–1)",
    description:
      "Normalized Difference Vegetation Index from Sentinel-2 surface reflectance.",
    interpretation:
      "Higher values indicate denser, healthier vegetation. Lower values suggest bare soil, urban surfaces, or water.",
    tLabel: "ndvi_label",
    tDesc: "ndvi_desc",
    tInterpretation: "ndvi_interpretation",
    legendStops: [
      { color: "#8b4513", label: "0 — bare / built", tLabel: "ndvi_stop_bare" },
      { color: "#f4e285", label: "0.3 — sparse", tLabel: "ndvi_stop_sparse" },
      { color: "#2d6a4f", label: "0.8 — dense vegetation", tLabel: "ndvi_stop_dense" },
    ],
  },
  no2: {
    id: "no2",
    label: "Nitrogen dioxide (NO₂)",
    shortLabel: "NO₂",
    source: "Sentinel-5P",
    unit: "µmol/m² (column)",
    description:
      "Tropospheric NO₂ column density composited over ~30 days from Sentinel-5P.",
    interpretation:
      "Elevated values point to traffic, industry, or other combustion sources. Use for relative hotspots, not point measurements.",
    tLabel: "no2_label",
    tShortLabel: "no2_short",
    tDesc: "no2_desc",
    tInterpretation: "no2_interpretation",
    legendStops: [
      { color: "#ffffb2", label: "Low", tLabel: "no2_stop_low" },
      { color: "#fd8d3c", label: "Moderate", tLabel: "no2_stop_moderate" },
      { color: "#e31a1c", label: "High", tLabel: "no2_stop_high" },
    ],
  },
  aerosol: {
    id: "aerosol",
    label: "Aerosol optical depth",
    shortLabel: "AOD",
    source: "Sentinel-5P",
    unit: "AOD index",
    description:
      "Aerosol optical depth indicating particulate matter loading in the atmosphere.",
    interpretation:
      "Higher values suggest more haze, dust, or smoke. Useful for regional pollution and dust events.",
    tLabel: "aerosol_label",
    tShortLabel: "aerosol_short",
    tDesc: "aerosol_desc",
    tInterpretation: "aerosol_interpretation",
    legendStops: [
      { color: "#f2f0f7", label: "Clear", tLabel: "aerosol_stop_clear" },
      { color: "#9e9ac8", label: "Moderate", tLabel: "aerosol_stop_moderate" },
      { color: "#6a51a3", label: "Heavy aerosol", tLabel: "aerosol_stop_heavy" },
    ],
  },
  lst: {
    id: "lst",
    label: "Land surface temperature",
    shortLabel: "LST",
    source: "Sentinel-3",
    unit: "K",
    description:
      "Land surface temperature derived from Sentinel-3 thermal infrared.",
    interpretation:
      "Warmer surfaces may reflect urban heat, dry soils, or sun-exposed terrain. Cooler areas often follow water or dense vegetation.",
    tLabel: "lst_label",
    tShortLabel: "lst_short",
    tDesc: "lst_desc",
    tInterpretation: "lst_interpretation",
    legendStops: [
      { color: "#313695", label: "280 K — cool", tLabel: "lst_stop_cool" },
      { color: "#fee090", label: "300 K", tLabel: "lst_stop_300k" },
      { color: "#a50026", label: "320 K — hot", tLabel: "lst_stop_hot" },
    ],
  },
};

export function getIndicatorMeta(indicator: string): IndicatorMeta | null {
  return INDICATOR_META[indicator] ?? null;
}

export function humanizeIndicatorId(indicator: string): string {
  return indicator
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function formatIndicatorValue(
  indicator: string,
  value: number,
): string {
  const meta = getIndicatorMeta(indicator);
  if (!meta) {
    return value.toFixed(3);
  }
  if (indicator === "lst") {
    const celsius = value - 273.15;
    return `${value.toFixed(1)} K (${celsius.toFixed(1)} °C)`;
  }
  if (indicator === "no2") {
    return `${value.toFixed(2)} µmol/m²`;
  }
  return `${value.toFixed(3)} ${meta.unit}`;
}
