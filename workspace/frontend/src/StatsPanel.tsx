import { volumeLabel } from "./format";
import type { InventorySummary } from "./types";

interface Props {
  summary: InventorySummary | null;
}

export default function StatsPanel({ summary }: Props) {
  if (!summary) {
    return (
      <section className="panel stats-panel" aria-label="Inventory summary">
        <p>Loading inventory summary.</p>
      </section>
    );
  }
  const expired = summary.expiry.buckets.expired ?? 0;
  const soon = summary.expiry.buckets.within_7_days ?? 0;
  return (
    <section className="panel stats-panel" aria-label="Inventory summary">
      <div className="stat-grid">
        <div className="stat">
          <span className="stat-value">{summary.available_units}</span>
          <span className="stat-label">Available of {summary.total_units} units</span>
        </div>
        <div className="stat">
          <span className="stat-value">{summary.irradiated_units}</span>
          <span className="stat-label">Irradiated units</span>
        </div>
        <div className="stat">
          <span className="stat-value">{volumeLabel(summary.available_volume_ml)}</span>
          <span className="stat-label">Available volume</span>
        </div>
        <div className="stat">
          <span className="stat-value">{expired}</span>
          <span className="stat-label">Expired, {soon} expiring within 7 days</span>
        </div>
      </div>
      <div className="group-strip" aria-label="Stock by blood group">
        {Object.entries(summary.by_group).map(([group, count]) => (
          <span key={group} className="group-chip">
            {group}: {count}
          </span>
        ))}
      </div>
      {summary.scarce_groups.length > 0 ? (
        <p className="scarce-note">
          Scarce groups:{" "}
          {summary.scarce_groups
            .map((entry) => entry.group + " (" + entry.available + ")")
            .join(", ")}
        </p>
      ) : null}
      <div className="shelf-strip" aria-label="Stock by shelf">
        {summary.by_shelf.map((shelf) => (
          <span key={shelf.shelf} title={shelf.description} className="shelf-chip">
            Shelf {shelf.shelf}: {shelf.units}
          </span>
        ))}
      </div>
    </section>
  );
}
