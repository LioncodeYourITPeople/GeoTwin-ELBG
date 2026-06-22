export type CatalogDistributionItem = {
  id: string;
  title: string;
  format: string;
  media_type: string;
  kind: string;
  url: string;
};

export type CatalogDatasetItem = {
  id: string;
  name: string;
  title: string;
  title_el?: string | null;
  description: string;
  upstream_source: string;
  upstream_url: string;
  license_id: string;
  license_uri: string;
  access_level: string;
  themes: string[];
  formats: string[];
  pilot_cases: string[];
  pipeline_graph?: string | null;
  pipeline_job_id?: string | null;
  cron_schedule?: string | null;
  accrual_periodicity?: string | null;
  update_frequency_label?: string | null;
  ngsi_entity_type?: string | null;
  storage_prefix?: string | null;
  spatial_coverage: string;
  distributions: CatalogDistributionItem[];
};

export type CatalogDatasetListResponse = {
  items: CatalogDatasetItem[];
  total: number;
};
