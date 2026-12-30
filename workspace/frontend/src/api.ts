import type {
  BloodUnit,
  CatalogFilters,
  CrossmatchRow,
  InventorySummary,
  Ward,
} from "./types";

export type { BloodUnit } from "./types";

interface ErrorBody {
  detail?: { code?: string; message?: string } | string;
}

export class ApiClientError extends Error {
  code: string;
  status: number;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function readJson<T>(response: Response, label: string): Promise<T> {
  const body = (await response.json().catch(() => ({}))) as ErrorBody & T;
  if (!response.ok) {
    const detail = body.detail;
    if (detail && typeof detail === "object") {
      throw new ApiClientError(
        response.status,
        detail.code ?? "REQUEST_FAILED",
        detail.message ?? label + " failed with status " + response.status,
      );
    }
    throw new ApiClientError(
      response.status,
      "REQUEST_FAILED",
      label + " failed with status " + response.status,
    );
  }
  return body as T;
}

function unitQuery(filters: CatalogFilters): string {
  const params = new URLSearchParams();
  if (filters.group !== "ALL") {
    const rh = filters.group.slice(-1);
    params.set("abo", filters.group.slice(0, -1));
    params.set("rh", rh);
  }
  if (filters.component !== "ALL") {
    params.set("component", filters.component);
  }
  if (filters.status !== "ALL") {
    params.set("status", filters.status);
  }
  if (filters.search.trim()) {
    params.set("search", filters.search.trim());
  }
  if (filters.irradiatedOnly) {
    params.set("irradiated", "true");
  }
  params.set("limit", "500");
  return params.toString();
}

export async function fetchUnits(filters: CatalogFilters): Promise<BloodUnit[]> {
  const response = await fetch("/api/v1/units?" + unitQuery(filters));
  const body = await readJson<{ units: BloodUnit[] }>(response, "Catalog request");
  return body.units;
}

export async function fetchUnit(unitId: string): Promise<BloodUnit> {
  const response = await fetch("/api/v1/units/" + encodeURIComponent(unitId));
  return readJson<BloodUnit>(response, "Unit request");
}

export async function fetchWards(): Promise<Ward[]> {
  const response = await fetch("/api/v1/wards");
  const body = await readJson<{ wards: Ward[] }>(response, "Ward request");
  return body.wards;
}

export async function fetchInventorySummary(): Promise<InventorySummary> {
  const response = await fetch("/api/v1/stats/inventory");
  return readJson<InventorySummary>(response, "Inventory summary request");
}

export async function fetchUnitCrossmatches(
  unitId: string,
): Promise<CrossmatchRow[]> {
  const response = await fetch(
    "/api/v1/units/" + encodeURIComponent(unitId) + "/crossmatches",
  );
  const body = await readJson<{ crossmatches: CrossmatchRow[] }>(
    response,
    "Crossmatch history request",
  );
  return body.crossmatches;
}
