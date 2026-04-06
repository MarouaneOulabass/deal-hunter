"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronUp, ChevronLeft, ChevronRight, ExternalLink } from "lucide-react";
import { formatDistanceToNow, parseISO } from "date-fns";
import clsx from "clsx";
import type { Deal, DealFilters, DealsResponse } from "../api";
import SignalBadge from "./SignalBadge";

interface DealTableProps {
  data: DealsResponse | undefined;
  filters: DealFilters;
  onSort: (column: string) => void;
  onPageChange: (page: number) => void;
  isLoading: boolean;
}

function scoreColor(score: number) {
  if (score >= 80) return "text-score-red";
  if (score >= 70) return "text-score-orange";
  if (score >= 50) return "text-score-yellow";
  return "text-muted";
}

function SortIcon({ column, sortBy, sortOrder }: { column: string; sortBy?: string; sortOrder?: string }) {
  if (sortBy !== column) return <ChevronDown size={12} className="text-muted-dark opacity-40" />;
  return sortOrder === "desc" ? (
    <ChevronDown size={12} className="text-highlight" />
  ) : (
    <ChevronUp size={12} className="text-highlight" />
  );
}

const COLUMNS = [
  { key: "score", label: "Score", width: "w-16" },
  { key: "title", label: "Title", width: "flex-1" },
  { key: "price", label: "Price", width: "w-24" },
  { key: "estimated_value", label: "Value", width: "w-24" },
  { key: "gap_percentage", label: "Gap%", width: "w-16" },
  { key: "platform", label: "Platform", width: "w-28" },
  { key: "detected_at", label: "Detected", width: "w-28" },
];

export default function DealTable({ data, filters, onSort, onPageChange, isLoading }: DealTableProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const deals = data?.deals || [];
  const totalPages = data?.total_pages || 1;
  const currentPage = data?.page || 1;

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-surface">
      {/* Header */}
      <div className="flex items-center border-b border-border bg-surface-alt px-4 py-2 text-xs font-semibold uppercase tracking-wider text-muted">
        {COLUMNS.map((col) => (
          <button
            key={col.key}
            onClick={() => onSort(col.key)}
            className={clsx(
              "flex items-center gap-1 transition-colors hover:text-foreground",
              col.width,
              col.key === "title" ? "min-w-0 flex-1" : "shrink-0"
            )}
          >
            {col.label}
            <SortIcon column={col.key} sortBy={filters.sort_by} sortOrder={filters.sort_order} />
          </button>
        ))}
        <div className="w-10 shrink-0" />
      </div>

      {/* Rows */}
      {isLoading && deals.length === 0 ? (
        <div className="px-4 py-12 text-center text-sm text-muted-dark">Loading deals...</div>
      ) : deals.length === 0 ? (
        <div className="px-4 py-12 text-center text-sm text-muted-dark">No deals found</div>
      ) : (
        deals.map((deal) => (
          <div key={deal.id}>
            <div
              onClick={() => setExpandedId(expandedId === deal.id ? null : deal.id)}
              className="flex cursor-pointer items-center px-4 py-2.5 text-sm transition-colors hover:bg-surface-alt border-b border-border/50"
            >
              {/* Score */}
              <div className="w-16 shrink-0">
                <span className={clsx("font-bold font-mono", scoreColor(deal.score))}>{deal.score}</span>
              </div>
              {/* Title */}
              <div className="min-w-0 flex-1 truncate pr-2 font-medium text-foreground">{deal.title}</div>
              {/* Price */}
              <div className="w-24 shrink-0 font-mono text-highlight">
                {deal.price.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
              </div>
              {/* Value */}
              <div className="w-24 shrink-0 font-mono text-muted">
                {deal.estimated_value.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
              </div>
              {/* Gap */}
              <div className="w-16 shrink-0 font-mono text-score-green">-{deal.gap_percentage}%</div>
              {/* Platform */}
              <div className="w-28 shrink-0 text-xs text-muted">{deal.platform}</div>
              {/* Date */}
              <div className="w-28 shrink-0 text-xs text-muted-dark">
                {(() => {
                  try {
                    return formatDistanceToNow(parseISO(deal.detected_at), { addSuffix: true });
                  } catch {
                    return deal.detected_at;
                  }
                })()}
              </div>
              {/* Link */}
              <div className="w-10 shrink-0 text-right">
                <Link
                  href={`/deals/${deal.id}`}
                  onClick={(e) => e.stopPropagation()}
                  className="text-highlight hover:text-highlight-dim"
                >
                  <ExternalLink size={14} />
                </Link>
              </div>
            </div>

            {/* Expanded row */}
            {expandedId === deal.id && (
              <ExpandedRow deal={deal} />
            )}
          </div>
        ))
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-border px-4 py-2">
          <span className="text-xs text-muted-dark">
            Page {currentPage} of {totalPages} ({data?.total || 0} deals)
          </span>
          <div className="flex items-center gap-1">
            <button
              onClick={() => onPageChange(currentPage - 1)}
              disabled={currentPage <= 1}
              className="rounded p-1 text-muted transition-colors hover:bg-surface-alt hover:text-foreground disabled:opacity-30"
            >
              <ChevronLeft size={16} />
            </button>
            {Array.from({ length: Math.min(totalPages, 5) }, (_, i) => {
              const start = Math.max(1, Math.min(currentPage - 2, totalPages - 4));
              const page = start + i;
              if (page > totalPages) return null;
              return (
                <button
                  key={page}
                  onClick={() => onPageChange(page)}
                  className={clsx(
                    "min-w-[28px] rounded px-1.5 py-0.5 text-xs font-medium transition-colors",
                    page === currentPage
                      ? "bg-highlight text-background"
                      : "text-muted hover:bg-surface-alt hover:text-foreground"
                  )}
                >
                  {page}
                </button>
              );
            })}
            <button
              onClick={() => onPageChange(currentPage + 1)}
              disabled={currentPage >= totalPages}
              className="rounded p-1 text-muted transition-colors hover:bg-surface-alt hover:text-foreground disabled:opacity-30"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function ExpandedRow({ deal }: { deal: Deal }) {
  return (
    <div className="border-b border-border bg-background/50 px-4 py-3">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {/* Images */}
        {deal.images.length > 0 && (
          <div className="flex gap-2 overflow-x-auto">
            {deal.images.slice(0, 3).map((img, i) => (
              <img
                key={i}
                src={img}
                alt={`${deal.title} - ${i + 1}`}
                className="h-20 w-20 shrink-0 rounded object-cover"
              />
            ))}
          </div>
        )}

        {/* Signals */}
        <div>
          <p className="mb-1.5 text-xs font-semibold text-muted">Signals</p>
          <div className="flex flex-wrap gap-1">
            {deal.signals.map((s) => (
              <SignalBadge key={s.type} type={s.type} label={s.label} confidence={s.confidence} showConfidence />
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-col gap-2">
          <Link
            href={`/deals/${deal.id}`}
            className="rounded bg-accent px-3 py-1.5 text-center text-xs font-medium text-foreground transition-colors hover:bg-accent-light"
          >
            View Details
          </Link>
          <a
            href={deal.url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded border border-highlight/40 px-3 py-1.5 text-center text-xs font-medium text-highlight transition-colors hover:bg-highlight/10"
          >
            Open Original Listing
          </a>
        </div>
      </div>
    </div>
  );
}
