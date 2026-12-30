import ExpiryBadge from "./ExpiryBadge";
import { componentLabel, groupLabel, statusLabel, volumeLabel } from "./format";
import type { BloodUnit } from "./types";

interface Props {
  units: BloodUnit[];
  selectedId: string | null;
  nowIso: string;
  onSelect: (unit: BloodUnit) => void;
}

export default function UnitCatalog({ units, selectedId, nowIso, onSelect }: Props) {
  if (units.length === 0) {
    return <p className="empty-note">No units match the current filters.</p>;
  }
  return (
    <table className="catalog" aria-label="Blood unit catalog">
      <thead>
        <tr>
          <th>Unit</th>
          <th>Group</th>
          <th>Component</th>
          <th>Irradiated</th>
          <th>Expires</th>
          <th>Status</th>
          <th>Shelf</th>
          <th>Volume</th>
        </tr>
      </thead>
      <tbody>
        {units.map((unit) => (
          <tr
            key={unit.id}
            className={unit.id === selectedId ? "selected" : ""}
            onClick={() => onSelect(unit)}
          >
            <td>{unit.id}</td>
            <td>{groupLabel(unit)}</td>
            <td>{componentLabel(unit.component)}</td>
            <td>{unit.irradiated ? "Yes" : "No"}</td>
            <td>
              <ExpiryBadge unit={unit} nowIso={nowIso} />
            </td>
            <td>
              <span className={"badge badge-" + unit.status.toLowerCase()}>
                {statusLabel(unit.status)}
              </span>
            </td>
            <td>{unit.shelf}</td>
            <td>{volumeLabel(unit.volume_ml)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
