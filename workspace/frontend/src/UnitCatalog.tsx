import type { BloodUnit } from "./api";

interface Props {
  units: BloodUnit[];
  selectedId: string | null;
  onSelect: (unit: BloodUnit) => void;
}

export default function UnitCatalog({ units, selectedId, onSelect }: Props) {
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
            <td>
              {unit.abo}
              {unit.rh}
            </td>
            <td>{unit.component}</td>
            <td>{unit.irradiated ? "Yes" : "No"}</td>
            <td>{unit.expires_at.slice(0, 10)}</td>
            <td>
              <span className={"badge badge-" + unit.status.toLowerCase()}>{unit.status}</span>
            </td>
            <td>{unit.shelf}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
