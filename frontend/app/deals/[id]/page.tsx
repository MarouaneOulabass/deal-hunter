"use client";

import { useQuery } from "@tanstack/react-query";
import { getDeal } from "../../api";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Clock,
  TrendingDown,
} from "lucide-react";
import { formatDistanceToNow, parseISO, format } from "date-fns";
import clsx from "clsx";
import SignalBadge from "../../components/SignalBadge";
import { useState } from "react";

function scoreColor(score: number) {
  if (score >= 80) return "text-score-red border-score-red";
  if (score >= 70) return "text-score-orange border-score-orange";
  if (score >= 50) return "text-score-yellow border-score-yellow";
  return "text-muted border-muted";
}

function scoreBg(score: number) {
  if (score >= 80) return "bg-score-red/10";
  if (score >= 70) return "bg-score-orange/10";
  if (score >= 50) return "bg-score-yellow/10";
  return "bg-slate-500/10";
}

export default function DealDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [showRaw, setShowRaw] = useState(false);
  const [selectedImage, setSelectedImage] = useState(0);

  const { data: deal, isLoading, error } = useQuery({
    queryKey: ["deal", id],
    queryFn: () => getDeal(id),
    enabled: !!id,
  });

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-highlight border-t-transparent" />
      </div>
    );
  }

  if (error || !deal) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4">
        <p className="text-muted">Deal not found.</p>
        <Link href="/" className="text-sm text-highlight hover:underline">
          Back to dashboard
        </Link>
      </div>
    );
  }

  const timeAgo = (() => {
    try {
      return formatDistanceToNow(parseISO(deal.detected_at), { addSuffix: true });
    } catch {
      return deal.detected_at;
    }
  })();

  const detectedDate = (() => {
    try {
      return format(parseISO(deal.detected_at), "MMMM d, yyyy 'at' HH:mm");
    } catch {
      return deal.detected_at;
    }
  })();

  return (
    <div className="mx-auto min-h-screen max-w-5xl px-4 py-6">
      {/* Back link */}
      <Link
        href="/"
        className="mb-6 inline-flex items-center gap-1.5 text-sm text-muted transition-colors hover:text-foreground"
      >
        <ArrowLeft size={14} />
        Back to deals
      </Link>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* Left: Images */}
        <div className="lg:col-span-3">
          {deal.images.length > 0 ? (
            <div className="space-y-3">
              <div className="overflow-hidden rounded-lg border border-border bg-surface">
                <img
                  src={deal.images[selectedImage]}
                  alt={deal.title}
                  className="h-80 w-full object-contain bg-background"
                />
              </div>
              {deal.images.length > 1 && (
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {deal.images.map((img, i) => (
                    <button
                      key={i}
                      onClick={() => setSelectedImage(i)}
                      className={clsx(
                        "h-16 w-16 shrink-0 overflow-hidden rounded border transition-all",
                        i === selectedImage
                          ? "border-highlight ring-1 ring-highlight"
                          : "border-border hover:border-muted-dark"
                      )}
                    >
                      <img src={img} alt="" className="h-full w-full object-cover" />
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center rounded-lg border border-border bg-surface text-muted-dark">
              No images available
            </div>
          )}

          {/* Description */}
          {deal.description && (
            <div className="mt-6 rounded-lg border border-border bg-surface p-4">
              <h3 className="mb-2 text-sm font-semibold text-muted">Description</h3>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground/80">
                {deal.description}
              </p>
            </div>
          )}
        </div>

        {/* Right: Info */}
        <div className="space-y-4 lg:col-span-2">
          {/* Title + Score */}
          <div className="rounded-lg border border-border bg-surface p-4">
            <div className="mb-3 flex items-start justify-between gap-3">
              <h1 className="text-lg font-bold leading-tight text-foreground">{deal.title}</h1>
              <div
                className={clsx(
                  "flex h-14 w-14 shrink-0 items-center justify-center rounded-xl border-2 text-xl font-black",
                  scoreColor(deal.score),
                  scoreBg(deal.score)
                )}
              >
                {deal.score}
              </div>
            </div>

            {/* Platform + time */}
            <div className="flex items-center gap-3 text-xs text-muted-dark">
              <span className="rounded bg-accent px-2 py-0.5 font-medium text-foreground">
                {deal.platform}
              </span>
              {deal.category && (
                <span className="rounded bg-surface-alt px-2 py-0.5">{deal.category}</span>
              )}
              <span className="flex items-center gap-1">
                <Clock size={10} />
                {timeAgo}
              </span>
            </div>
          </div>

          {/* Price comparison */}
          <div className="rounded-lg border border-border bg-surface p-4">
            <h3 className="mb-3 text-sm font-semibold text-muted">Market Value Comparison</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted">Listed Price</span>
                <span className="text-lg font-bold text-highlight">
                  {deal.price.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted">Estimated Value</span>
                <span className="text-lg font-bold text-foreground">
                  {deal.estimated_value.toLocaleString("fr-FR", { style: "currency", currency: "EUR" })}
                </span>
              </div>
              <div className="h-px bg-border" />
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1 text-sm text-score-green">
                  <TrendingDown size={14} />
                  Price Gap
                </span>
                <span className="text-lg font-black text-score-green">-{deal.gap_percentage}%</span>
              </div>
              {/* Visual bar */}
              <div className="relative h-3 overflow-hidden rounded-full bg-surface-alt">
                <div
                  className="absolute left-0 top-0 h-full rounded-full bg-highlight"
                  style={{ width: `${100 - deal.gap_percentage}%` }}
                />
                <div
                  className="absolute right-0 top-0 h-full rounded-full bg-score-green/40"
                  style={{ width: `${deal.gap_percentage}%` }}
                />
              </div>
              <p className="text-center text-xs text-muted-dark">
                Listed at {100 - deal.gap_percentage}% of market value
              </p>
            </div>
          </div>

          {/* Signals */}
          <div className="rounded-lg border border-border bg-surface p-4">
            <h3 className="mb-3 text-sm font-semibold text-muted">
              Detected Signals ({deal.signals.length})
            </h3>
            <div className="space-y-2">
              {deal.signals.map((signal) => (
                <div key={signal.type} className="flex items-start gap-3">
                  <SignalBadge type={signal.type} label={signal.label} />
                  <div className="min-w-0 flex-1">
                    {signal.description && (
                      <p className="text-xs text-muted-dark">{signal.description}</p>
                    )}
                    {/* Confidence bar */}
                    <div className="mt-1 flex items-center gap-2">
                      <div className="h-1 flex-1 overflow-hidden rounded-full bg-surface-alt">
                        <div
                          className="h-full rounded-full bg-highlight"
                          style={{ width: `${signal.confidence * 100}%` }}
                        />
                      </div>
                      <span className="text-[10px] text-muted-dark">
                        {Math.round(signal.confidence * 100)}%
                      </span>
                    </div>
                  </div>
                </div>
              ))}
              {deal.signals.length === 0 && (
                <p className="text-xs text-muted-dark">No signals detected.</p>
              )}
            </div>
          </div>

          {/* Actions */}
          <div className="space-y-2">
            <a
              href={deal.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-highlight py-2.5 text-sm font-semibold text-background transition-colors hover:bg-highlight-dim"
            >
              <ExternalLink size={14} />
              View Original Listing
            </a>
          </div>

          {/* Metadata */}
          <div className="rounded-lg border border-border bg-surface p-4 text-xs text-muted-dark">
            <div className="space-y-1">
              <div className="flex justify-between">
                <span>Detected</span>
                <span className="text-foreground/70">{detectedDate}</span>
              </div>
              {deal.seller_type && (
                <div className="flex justify-between">
                  <span>Seller Type</span>
                  <span className="text-foreground/70">{deal.seller_type}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span>Deal ID</span>
                <span className="font-mono text-foreground/70">{deal.id}</span>
              </div>
            </div>
          </div>

          {/* Raw data */}
          {deal.raw_data && (
            <div className="rounded-lg border border-border bg-surface">
              <button
                onClick={() => setShowRaw(!showRaw)}
                className="flex w-full items-center justify-between px-4 py-2.5 text-sm text-muted transition-colors hover:text-foreground"
              >
                <span>Raw Data</span>
                {showRaw ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              </button>
              {showRaw && (
                <pre className="max-h-72 overflow-auto border-t border-border p-4 text-xs text-muted-dark">
                  {JSON.stringify(deal.raw_data, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
