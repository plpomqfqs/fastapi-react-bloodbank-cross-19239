import type { BloodUnit } from "./types";

export function groupLabel(unit: Pick<BloodUnit, "abo" | "rh">): string {
  return unit.abo + unit.rh;
}

export function componentLabel(component: string): string {
  if (component === "RBC") {
    return "Red cells";
  }
  if (component === "PLASMA") {
    return "Plasma";
  }
  return component;
}

export function expiryDate(iso: string): string {
  return iso.slice(0, 10);
}

export function expiryTone(iso: string, nowIso: string): "expired" | "soon" | "ok" {
  const expires = Date.parse(iso);
  const now = Date.parse(nowIso);
  if (Number.isNaN(expires) || Number.isNaN(now)) {
    return "ok";
  }
  const days = (expires - now) / 86400000;
  if (days <= 0) {
    return "expired";
  }
  if (days <= 7) {
    return "soon";
  }
  return "ok";
}

export function volumeLabel(volumeMl: number): string {
  if (volumeMl >= 1000) {
    return (volumeMl / 1000).toFixed(2) + " L";
  }
  return volumeMl + " ml";
}

export function percentLabel(rate: number | null): string {
  if (rate === null) {
    return "No history";
  }
  return Math.round(rate * 100) + "% compatible";
}

export function statusLabel(status: string): string {
  return status.charAt(0) + status.slice(1).toLowerCase();
}
