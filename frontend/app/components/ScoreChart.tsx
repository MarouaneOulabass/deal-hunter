"use client";

import { useQuery } from "@tanstack/react-query";
import { getStats } from "../api";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { format, parseISO } from "date-fns";

export default function ScoreChart() {
  const { data: stats } = useQuery({
    queryKey: ["stats"],
    queryFn: getStats,
  });

  const chartData = stats?.deals_over_time || [];

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <h3 className="mb-4 text-sm font-semibold text-muted">Deals Over Time</h3>
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
            <defs>
              <linearGradient id="gradHigh" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="gradMedium" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="gradLow" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#00b4d8" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#00b4d8" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis
              dataKey="date"
              tickFormatter={(v) => {
                try {
                  return format(parseISO(v), "MMM d");
                } catch {
                  return v;
                }
              }}
              tick={{ fill: "#64748b", fontSize: 11 }}
              stroke="#1e293b"
            />
            <YAxis tick={{ fill: "#64748b", fontSize: 11 }} stroke="#1e293b" />
            <Tooltip
              contentStyle={{
                backgroundColor: "#1a1a2e",
                border: "1px solid #334155",
                borderRadius: "8px",
                fontSize: "12px",
              }}
              labelFormatter={(v) => {
                try {
                  return format(parseISO(v as string), "MMM d, yyyy");
                } catch {
                  return v as string;
                }
              }}
            />
            <Legend
              wrapperStyle={{ fontSize: "11px", color: "#94a3b8" }}
            />
            <Area
              type="monotone"
              dataKey="high"
              name="Score 80+"
              stackId="1"
              stroke="#ef4444"
              fill="url(#gradHigh)"
              strokeWidth={1.5}
            />
            <Area
              type="monotone"
              dataKey="medium"
              name="Score 50-79"
              stackId="1"
              stroke="#f59e0b"
              fill="url(#gradMedium)"
              strokeWidth={1.5}
            />
            <Area
              type="monotone"
              dataKey="low"
              name="Score <50"
              stackId="1"
              stroke="#00b4d8"
              fill="url(#gradLow)"
              strokeWidth={1.5}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
