import { BLOOD_GROUPS, type CatalogFilters } from "./types";

interface Props {
  filters: CatalogFilters;
  onChange: (filters: CatalogFilters) => void;
  visibleCount: number;
}

export default function FilterBar({ filters, onChange, visibleCount }: Props) {
  function update(patch: Partial<CatalogFilters>) {
    onChange({ ...filters, ...patch });
  }

  return (
    <section className="panel filter-bar" aria-label="Catalog filters">
      <label className="filter">
        Blood group
        <select
          aria-label="Filter by blood group"
          value={filters.group}
          onChange={(event) => update({ group: event.target.value })}
        >
          <option value="ALL">All groups</option>
          {BLOOD_GROUPS.map((group) => (
            <option key={group} value={group}>
              {group}
            </option>
          ))}
        </select>
      </label>
      <label className="filter">
        Component
        <select
          aria-label="Filter by component"
          value={filters.component}
          onChange={(event) => update({ component: event.target.value })}
        >
          <option value="ALL">All components</option>
          <option value="RBC">Red cells</option>
          <option value="PLASMA">Plasma</option>
        </select>
      </label>
      <label className="filter">
        Status
        <select
          aria-label="Filter by status"
          value={filters.status}
          onChange={(event) => update({ status: event.target.value })}
        >
          <option value="ALL">All statuses</option>
          <option value="AVAILABLE">Available</option>
          <option value="RESERVED">Reserved</option>
          <option value="ISSUED">Issued</option>
        </select>
      </label>
      <label className="filter">
        Search shelf or unit
        <input
          aria-label="Search shelf or unit"
          value={filters.search}
          placeholder="U-0001 or A1"
          onChange={(event) => update({ search: event.target.value })}
        />
      </label>
      <label className="filter checkbox-filter">
        <input
          type="checkbox"
          checked={filters.irradiatedOnly}
          onChange={(event) => update({ irradiatedOnly: event.target.checked })}
        />
        Irradiated only
      </label>
      <p className="filter-count">{visibleCount} units shown</p>
    </section>
  );
}
