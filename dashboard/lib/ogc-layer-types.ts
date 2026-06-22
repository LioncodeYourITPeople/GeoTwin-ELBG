export type OgcServiceType = "wms" | "wfs";

export type OgcLayerItem = {
  id: string;
  name: string;
  title: string;
  service: OgcServiceType;
  pilot_region: string | null;
  group: "reference" | "environmental" | "vulnerability" | string;
  style?: string | null;
  indicator?: string | null;
  typename?: string | null;
  template_url?: string;
  proxy_wms?: string;
};

export type OgcLayerGroup = {
  id: string;
  title: string;
  layers: string[];
};

export type OgcLayerListResponse = {
  workspace: string;
  wms_path: string;
  wfs_path: string;
  layer_groups: OgcLayerGroup[];
  items: OgcLayerItem[];
  total: number;
};

export type WmsOverlayConfig = {
  id: string;
  sourceId: string;
  layerId: string;
  opacity: number;
};

export type WfsOverlayConfig = {
  id: string;
  sourceId: string;
  layerId: string;
  typename: string;
};
