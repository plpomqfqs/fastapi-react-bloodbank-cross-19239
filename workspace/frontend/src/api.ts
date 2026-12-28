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

export async function fetchUnits(): Promise<BloodUnit[]> {
  const response = await fetch("/api/v1/units");
  if (!response.ok) {
    throw new Error("Catalog request failed with status " + response.status);
  }
  const body = await response.json();
  return body.units as BloodUnit[];
}
