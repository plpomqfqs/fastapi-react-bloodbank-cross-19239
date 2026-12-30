import { useMemo, useState } from "react";
import FilterBar from "./FilterBar";
import StatsPanel from "./StatsPanel";
import UnitCatalog from "./UnitCatalog";
import UnitDetail from "./UnitDetail";
import WardDirectory from "./WardDirectory";
import { useCatalog, useUnitHistory } from "./hooks";
import { EMPTY_FILTERS, type BloodUnit, type CatalogFilters } from "./types";

const FIXTURE_NOW_ISO = "2027-01-04T08:00:00+00:00";

export default function App() {
  const [filters, setFilters] = useState<CatalogFilters>(EMPTY_FILTERS);
  const [selected, setSelected] = useState<BloodUnit | null>(null);
  const catalog = useCatalog(filters);
  const history = useUnitHistory(selected?.id ?? null);

  const selectedFresh = useMemo(() => {
    if (!selected) {
      return null;
    }
    return catalog.units.find((unit) => unit.id === selected.id) ?? selected;
  }, [catalog.units, selected]);

  return (
    <main className="shell">
      <header className="masthead">
        <div>
          <h1>Blood Bank Workbench</h1>
          <p>Synthetic inventory for transfusion workflow evaluation.</p>
        </div>
        <button type="button" onClick={catalog.refresh}>
          Refresh catalog
        </button>
      </header>
      {catalog.error ? (
        <div role="alert" className="alert alert-error">
          {catalog.error}
        </div>
      ) : null}
      <StatsPanel summary={catalog.summary} />
      <FilterBar
        filters={filters}
        onChange={setFilters}
        visibleCount={catalog.units.length}
      />
      <section className="panel">
        {catalog.loading && catalog.units.length === 0 ? (
          <p>Loading catalog.</p>
        ) : (
          <UnitCatalog
            units={catalog.units}
            selectedId={selectedFresh?.id ?? null}
            nowIso={FIXTURE_NOW_ISO}
            onSelect={setSelected}
          />
        )}
      </section>
      {selectedFresh ? (
        <UnitDetail unit={selectedFresh} history={history} wards={catalog.wards} />
      ) : (
        <section className="panel">
          <p className="empty-note">
            Select a catalog row to inspect the unit and its laboratory history.
          </p>
        </section>
      )}
      <WardDirectory wards={catalog.wards} />
    </main>
  );
}
