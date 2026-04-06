"use client";

import { useQuery } from "@tanstack/react-query";
import { getStats } from "../api";
import { TrendingUp, TrendingDown, Target, BarChart3, Zap, Radio } from "lucide-react";
import clsx from "clsx";

function StatCard({
  label,
  value,
  change,
  icon: Icon,
  format,
}: {
  label: string;
  value: number | undefined;
  change?: number;
  icon: React.ElementType;
  format?: (v: number) => string;
}) {
  const formatted = value !== undefined ? (format ? format(value) : String(value)) : "--";
  const isPositive = change !== undefined && change > 0;
  const isNegative = change !== undefined && change < 0;

  return (
    <div className="flex items-center gap-3 rounded-lg border border-border bg-surface px-4 py-3">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-accent/50">
        <Icon size={18} className="text-highlight" />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted">{label}</p>
        <div className="flex items-baseline gap-2">
          <p className="text-xl font-bold text-foreground">{formatted}</p>
          {change !== undefined && change !== 0 && (
            <span
              className={clsx(
                "flex items-center gap-0.5 text-xs font-medium",
                isPositive && "text-score-green",
                isNegative && "text-score-red"
              )}
            >
              {isPositive ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
              {Math.abs(change)}%
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

export default function StatsBar() {
  const { data: stats } = useQuery({
    queryKey: ["stats"],
    queryFn: getStats,
  });

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <StatCard
        label="Deals Today"
        value={stats?.total_deals_today}
        change={stats?.total_deals_today_change}
        icon={Target}
      />
      <StatCard
        label="Avg Score"
        value={stats?.average_score}
        change={stats?.average_score_change}
        icon={BarChart3}
        format={(v) => v.toFixed(1)}
      />
      <StatCard
        label="Best Score"
        value={stats?.best_deal_score}
        icon={Zap}
      />
      <StatCard
        label="Active Platforms"
        value={stats?.active_platforms}
        icon={Radio}
      />
    </div>
  );
}
