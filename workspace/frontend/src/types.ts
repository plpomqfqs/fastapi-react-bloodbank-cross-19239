export interface BloodUnit {
  id: string;
  abo: string;
  rh: string;
  component: string;
  irradiated: boolean;
  expires_at: string;
  status: string;
  shelf: string;
  volume_ml: number;
}

export interface Ward {
  id: string;
  name: string;
  floor: number;
  specialty: string;
  crossmatch_count: number;
  compatible_rate: number | null;
}

export interface CrossmatchRow {
  id: string;
  unit_id: string;
  ward_id: string;
  result: string;
  recorded_at: string;
}

export interface ShelfSummary {
  shelf: string;
  description: string;
  units: number;
}

export interface ExpirySummary {
  buckets: Record<string, number>;
  by_component: Record<string, Record<string, number>>;
  expired_unit_ids: string[];
  next_to_expire: Array<{
    id: string;
    component: string;
    abo: string;
    rh: string;
    expires_at: string;
    days_remaining: number;
    status: string;
  }>;
}

export interface InventorySummary {
  total_units: number;
  available_units: number;
  irradiated_units: number;
  total_volume_ml: number;
  available_volume_ml: number;
  by_group: Record<string, number>;
  by_component: Record<string, number>;
  by_status: Record<string, number>;
  by_shelf: ShelfSummary[];
  group_component_matrix: Record<string, Record<string, number>>;
  expiry: ExpirySummary;
  scarce_groups: Array<{ group: string; available: number }>;
  wards_by_floor: Array<{ floor: number; ward_ids: string[] }>;
}

export interface CatalogFilters {
  group: string;
  component: string;
  status: string;
  search: string;
  irradiatedOnly: boolean;
}

export const EMPTY_FILTERS: CatalogFilters = {
  group: "ALL",
  component: "ALL",
  status: "ALL",
  search: "",
  irradiatedOnly: false,
};

export const BLOOD_GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"];
