"use client";

import { useState } from "react";
import { Search, RotateCcw } from "lucide-react";
import type { DealFilters } from "../api";

const PLATFORMS = ["eBay", "LeBonCoin", "Vinted", "Interencheres", "Catawiki"];

interface FiltersProps {
  filters: DealFilters;
  onApply: (filters: DealFilters) => void;
}

export default function Filters({ filters, onApply }: FiltersProps) {
  const [local, setLocal] = useState<DealFilters>(filters);

  function update(patch: Partial<DealFilters>) {
    setLocal((prev) => ({ ...prev, ...patch }));
  }

  function togglePlatform(p: string) {
    const current = local.platforms || [];
    const next = current.includes(p)
      ? current.filter((x) => x !== p)
      : [...current, p];
    update({ platforms: next.length > 0 ? next : undefined });
  }

  function reset() {
    const empty: DealFilters = {};
    setLocal(empty);
    onApply(empty);
  }

  function apply() {
    onApply(local);
  }

  return (
    <div className="flex flex-col gap-4 rounded-lg border border-border bg-surface p-4">
      <h3 className="text-sm font-semibold text-muted uppercase tracking-wider">Filters</h3>

      {/* Search */}
      <div>
        <label className="mb-1 block text-xs text-muted">Search</label>
        <div className="relative">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-dark" />
          <input
            type="text"
            value={local.search || ""}
            onChange={(e) => update({ search: e.target.value || undefined })}
            placeholder="Keywords..."
            className="w-full rounded-md border border-border bg-background py-1.5 pl-8 pr-3 text-sm text-foreground placeholder-muted-dark focus:border-highlight focus:outline-none"
          />
        </div>
      </div>

      {/* Score Range */}
      <div>
        <label className="mb-1 block text-xs text-muted">
          Score: {local.score_min ?? 0} - {local.score_max ?? 100}
        </label>
        <div className="flex items-center gap-2">
          <input
            type="range"
            min={0}
            max={100}
            value={local.score_min ?? 0}
            onChange={(e) => update({ score_min: Number(e.target.value) || undefined })}
            className="flex-1"
          />
          <input
            type="range"
            min={0}
            max={100}
            value={local.score_max ?? 100}
            onChange={(e) => update({ score_max: Number(e.target.value) || undefined })}
            className="flex-1"
          />
        </div>
      </div>

      {/* Platforms */}
      <div>
        <label className="mb-1.5 block text-xs text-muted">Platforms</label>
        <div className="flex flex-col gap-1.5">
          {PLATFORMS.map((p) => (
            <label key={p} className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={local.platforms?.includes(p) ?? false}
                onChange={() => togglePlatform(p)}
                className="h-3.5 w-3.5 rounded border-border accent-highlight"
              />
              {p}
            </label>
          ))}
        </div>
      </div>

      {/* Price Range */}
      <div>
        <label className="mb-1 block text-xs text-muted">Price Range</label>
        <div className="flex items-center gap-2">
          <input
            type="number"
            value={local.price_min ?? ""}
            onChange={(e) => update({ price_min: e.target.value ? Number(e.target.value) : undefined })}
            placeholder="Min"
            className="w-full rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground placeholder-muted-dark focus:border-highlight focus:outline-none"
          />
          <span className="text-muted-dark text-xs">-</span>
          <input
            type="number"
            value={local.price_max ?? ""}
            onChange={(e) => update({ price_max: e.target.value ? Number(e.target.value) : undefined })}
            placeholder="Max"
            className="w-full rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground placeholder-muted-dark focus:border-highlight focus:outline-none"
          />
        </div>
      </div>

      {/* Date Range */}
      <div>
        <label className="mb-1 block text-xs text-muted">Date Range</label>
        <div className="flex flex-col gap-1.5">
          <input
            type="date"
            value={local.date_from || ""}
            onChange={(e) => update({ date_from: e.target.value || undefined })}
            className="w-full rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground focus:border-highlight focus:outline-none"
          />
          <input
            type="date"
            value={local.date_to || ""}
            onChange={(e) => update({ date_to: e.target.value || undefined })}
            className="w-full rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground focus:border-highlight focus:outline-none"
          />
        </div>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2 pt-1">
        <button
          onClick={apply}
          className="flex-1 rounded-md bg-highlight px-3 py-1.5 text-sm font-medium text-background transition-colors hover:bg-highlight-dim"
        >
          Apply
        </button>
        <button
          onClick={reset}
          className="flex items-center gap-1 rounded-md border border-border px-3 py-1.5 text-sm text-muted transition-colors hover:bg-surface-alt hover:text-foreground"
        >
          <RotateCcw size={12} />
          Reset
        </button>
      </div>
    </div>
  );
}
