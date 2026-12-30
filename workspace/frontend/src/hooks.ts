import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchInventorySummary,
  fetchUnitCrossmatches,
  fetchUnits,
  fetchWards,
} from "./api";
import type {
  BloodUnit,
  CatalogFilters,
  CrossmatchRow,
  InventorySummary,
  Ward,
} from "./types";

export interface CatalogState {
  units: BloodUnit[];
  wards: Ward[];
  summary: InventorySummary | null;
  loading: boolean;
  error: string;
  refresh: () => void;
}

export function useCatalog(filters: CatalogFilters): CatalogState {
  const [units, setUnits] = useState<BloodUnit[]>([]);
  const [wards, setWards] = useState<Ward[]>([]);
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadCount, setReloadCount] = useState(0);
  const requestId = useRef(0);

  const refresh = useCallback(() => {
    setReloadCount((count) => count + 1);
  }, []);

  useEffect(() => {
    const current = ++requestId.current;
    setLoading(true);
    Promise.all([
      fetchUnits(filters),
      fetchWards(),
      fetchInventorySummary(),
    ])
      .then(([nextUnits, nextWards, nextSummary]) => {
        if (requestId.current !== current) {
          return;
        }
        setUnits(nextUnits);
        setWards(nextWards);
        setSummary(nextSummary);
        setError("");
      })
      .catch((caught: Error) => {
        if (requestId.current === current) {
          setError(caught.message);
        }
      })
      .finally(() => {
        if (requestId.current === current) {
          setLoading(false);
        }
      });
  }, [filters, reloadCount]);

  return { units, wards, summary, loading, error, refresh };
}

export function useUnitHistory(unitId: string | null): CrossmatchRow[] {
  const [rows, setRows] = useState<CrossmatchRow[]>([]);

  useEffect(() => {
    if (!unitId) {
      setRows([]);
      return;
    }
    let cancelled = false;
    fetchUnitCrossmatches(unitId)
      .then((nextRows) => {
        if (!cancelled) {
          setRows(nextRows);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRows([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [unitId]);

  return rows;
}
