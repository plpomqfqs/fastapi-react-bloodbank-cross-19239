import { useEffect, useMemo, useState } from "react";
import { fetchUnits, type BloodUnit } from "./api";
import UnitCatalog from "./UnitCatalog";

export default function App() {
  const [units, setUnits] = useState<BloodUnit[]>([]);
  const [selected, setSelected] = useState<BloodUnit | null>(null);
  const [groupFilter, setGroupFilter] = useState("ALL");
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    fetchUnits()
      .then(setUnits)
      .catch((error: Error) => setLoadError(error.message));
  }, []);

  const visible = useMemo(
    () =>
      groupFilter === "ALL"
        ? units
        : units.filter((unit) => unit.abo + unit.rh === groupFilter),
    [units, groupFilter],
  );

  return (
    <main className="shell">
      <header className="masthead">
        <div>
          <h1>Blood Bank Workbench</h1>
          <p>Synthetic inventory for transfusion workflow evaluation.</p>
        </div>
        <label className="filter">
          Blood group
          <select
            aria-label="Filter by blood group"
            value={groupFilter}
            onChange={(event) => setGroupFilter(event.target.value)}
          >
            <option value="ALL">All groups</option>
            {["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"].map((group) => (
              <option key={group} value={group}>
                {group}
              </option>
            ))}
          </select>
        </label>
      </header>
      {loadError ? (
        <div role="alert" className="alert alert-error">
          {loadError}
        </div>
      ) : null}
      <section className="panel">
        <UnitCatalog units={visible} selectedId={selected?.id ?? null} onSelect={setSelected} />
      </section>
      {selected ? (
        <aside className="panel detail" aria-label="Selected unit detail">
          <h2>{selected.id}</h2>
          <p>
            {selected.abo}
            {selected.rh} {selected.component}, {selected.volume_ml} ml, shelf {selected.shelf},
            expires {selected.expires_at.slice(0, 10)}.
          </p>
        </aside>
      ) : null}
    </main>
  );
}
