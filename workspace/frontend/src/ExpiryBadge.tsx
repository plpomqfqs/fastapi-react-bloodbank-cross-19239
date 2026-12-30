import { expiryDate, expiryTone } from "./format";
import type { BloodUnit } from "./types";

interface Props {
  unit: BloodUnit;
  nowIso: string;
}

export default function ExpiryBadge({ unit, nowIso }: Props) {
  const tone = expiryTone(unit.expires_at, nowIso);
  const label =
    tone === "expired"
      ? "Expired " + expiryDate(unit.expires_at)
      : tone === "soon"
        ? "Expires soon " + expiryDate(unit.expires_at)
        : expiryDate(unit.expires_at);
  return <span className={"expiry expiry-" + tone}>{label}</span>;
}
