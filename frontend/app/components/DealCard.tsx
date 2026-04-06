"use client";

import Link from "next/link";
import { ExternalLink, Clock } from "lucide-react";
import { formatDistanceToNow, parseISO } from "date-fns";
import clsx from "clsx";
import type { Deal } from "../api";
import SignalBadge from "./SignalBadge";

function scoreColor(score: number) {
  if (score >= 80) return "bg-score-red/20 text-score-red border-score-red/40";
  if (score >= 70) return "bg-score-orange/20 text-score-orange border-score-orange/40";
  if (score >= 50) return "bg-score-yellow/20 text-score-yellow border-score-yellow/40";
  return "bg-slate-500/20 text-slate-400 border-slate-500/30";
}

function platformColor(platform: string) {
  const map: Record<string, string> = {
    eBay: "bg-blue-600/20 text-blue-300",
    LeBonCoin: "bg-orange/20 text-orange",
    Vinted: "bg-teal-500/20 text-teal-300",
    Interencheres: "bg-purple-500/20 text-purple-300",
    Catawiki: "bg-amber-500/20 text-amber-300",
  };
  return map[platform] || "bg-slate-500/20 text-slate-300";
}

export default function DealCard({ deal }: { deal: Deal }) {
  const timeAgo = (() => {
    try {
      return formatDistanceToNow(parseISO(deal.detected_at), { addSuffix: true });
    } catch {
      return deal.detected_at;
    }
  })();

  return (
    <Link
      href={`/deals/${deal.id}`}
      className="group flex flex-col overflow-hidden rounded-lg border border-border bg-surface transition-all hover:border-highlight/40 hover:bg-surface-alt"
    >
      {/* Thumbnail */}
      {deal.images.length > 0 && (
        <div className="relative h-36 w-full overflow-hidden bg-background">
          <img
            src={deal.images[0]}
            alt={deal.title}
            className="h-full w-full object-cover transition-transform group-hover:scale-105"
          />
          <div
            className={clsx(
              "absolute left-2 top-2 flex h-8 w-8 items-center justify-center rounded-full border text-xs font-bold",
              scoreColor(deal.score)
            )}
          >
            {deal.score}
          </div>
        </div>
      )}

      <div className="flex flex-1 flex-col gap-2 p-3">
        {/* No image: show score inline */}
        {deal.images.length === 0 && (
          <div className="flex items-center gap-2">
            <span
              className={clsx(
                "inline-flex h-7 w-7 items-center justify-center rounded-full border text-xs font-bold",
                scoreColor(deal.score)
              )}
            >
              {deal.score}
            </span>
          </div>
        )}

        {/* Title */}
        <h3 className="line-clamp-2 text-sm font-semibold leading-tight text-foreground">
          {deal.title}
        </h3>

        {/* Price block */}
        <div className="flex items-baseline gap-2">
          <span className="text-base font-bold text-highlight">
            {deal.price.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
          </span>
          <span className="text-xs text-muted line-through">
            {deal.estimated_value.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
          </span>
          <span className="rounded bg-score-green/20 px-1 py-0.5 text-xs font-medium text-score-green">
            -{deal.gap_percentage}%
          </span>
        </div>

        {/* Platform + time */}
        <div className="flex items-center gap-2 text-xs">
          <span className={clsx("rounded px-1.5 py-0.5 font-medium", platformColor(deal.platform))}>
            {deal.platform}
          </span>
          <span className="flex items-center gap-1 text-muted-dark">
            <Clock size={10} />
            {timeAgo}
          </span>
        </div>

        {/* Signals */}
        {deal.signals.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-1">
            {deal.signals.slice(0, 3).map((s) => (
              <SignalBadge key={s.type} type={s.type} label={s.label} />
            ))}
            {deal.signals.length > 3 && (
              <span className="text-xs text-muted-dark">+{deal.signals.length - 3}</span>
            )}
          </div>
        )}

        {/* External link */}
        <div className="mt-auto pt-2">
          <span
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              window.open(deal.url, "_blank");
            }}
            className="inline-flex items-center gap-1 text-xs text-highlight transition-colors hover:text-highlight-dim"
          >
            <ExternalLink size={10} />
            View listing
          </span>
        </div>
      </div>
    </Link>
  );
}
