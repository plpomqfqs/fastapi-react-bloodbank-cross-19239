import { componentLabel, groupLabel, percentLabel, volumeLabel } from "./format";
import type { BloodUnit, CrossmatchRow, Ward } from "./types";

interface Props {
  unit: BloodUnit;
  history: CrossmatchRow[];
  wards: Ward[];
}

export default function UnitDetail({ unit, history, wards }: Props) {
  const wardName = (wardId: string) =>
    wards.find((ward) => ward.id === wardId)?.name ?? wardId;
  const compatible = history.filter((row) => row.result === "COMPATIBLE").length;
  const rate = history.length === 0 ? null : compatible / history.length;
  return (
    <aside className="panel detail" aria-label="Selected unit detail">
      <h2>
        {unit.id}, {groupLabel(unit)} {componentLabel(unit.component)}
      </h2>
      <dl className="detail-grid">
        <div>
          <dt>Status</dt>
          <dd>{unit.status}</dd>
        </div>
        <div>
          <dt>Shelf</dt>
          <dd>{unit.shelf}</dd>
        </div>
        <div>
          <dt>Volume</dt>
          <dd>{volumeLabel(unit.volume_ml)}</dd>
        </div>
        <div>
          <dt>Irradiated</dt>
          <dd>{unit.irradiated ? "Yes" : "No"}</dd>
        </div>
        <div>
          <dt>Expires</dt>
          <dd>{unit.expires_at.slice(0, 10)}</dd>
        </div>
        <div>
          <dt>Laboratory history</dt>
          <dd>
            {history.length} crossmatches, {percentLabel(rate)}
          </dd>
        </div>
      </dl>
      {history.length > 0 ? (
        <ul className="history-list">
          {history.map((row) => (
            <li key={row.id}>
              {row.id} for {wardName(row.ward_id)} ({row.ward_id}): {row.result},{" "}
              {row.recorded_at.slice(0, 10)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="empty-note">No historical crossmatches mention this unit.</p>
      )}
    </aside>
  );
}
