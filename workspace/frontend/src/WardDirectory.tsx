import { percentLabel } from "./format";
import type { Ward } from "./types";

interface Props {
  wards: Ward[];
}

export default function WardDirectory({ wards }: Props) {
  return (
    <section className="panel ward-panel" aria-label="Ward directory">
      <h2>Ward directory</h2>
      <div className="ward-grid">
        {wards.map((ward) => (
          <article key={ward.id} className="ward-card">
            <h3>
              {ward.id} {ward.name}
            </h3>
            <p>{ward.specialty}</p>
            <p className="ward-meta">
              Floor {ward.floor}, {ward.crossmatch_count} historical crossmatches ·{" "}
              {percentLabel(ward.compatible_rate)}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}
