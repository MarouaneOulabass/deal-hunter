"use client";

import {
  Tag,
  Eye,
  Clock,
  Camera,
  Layers,
  SpellCheck,
  HelpCircle,
  type LucideIcon,
} from "lucide-react";
import clsx from "clsx";

const SIGNAL_CONFIG: Record<string, { icon: LucideIcon; color: string }> = {
  misspelling: { icon: SpellCheck, color: "bg-purple-500/20 text-purple-300 border-purple-500/30" },
  low_views: { icon: Eye, color: "bg-blue-500/20 text-blue-300 border-blue-500/30" },
  ending_soon: { icon: Clock, color: "bg-red-500/20 text-red-300 border-red-500/30" },
  bad_photos: { icon: Camera, color: "bg-amber-500/20 text-amber-300 border-amber-500/30" },
  undervalued_lot: { icon: Layers, color: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30" },
  wrong_category: { icon: Tag, color: "bg-cyan-500/20 text-cyan-300 border-cyan-500/30" },
  vague_title: { icon: HelpCircle, color: "bg-orange-500/20 text-orange-300 border-orange-500/30" },
};

interface SignalBadgeProps {
  type: string;
  label: string;
  confidence?: number;
  showConfidence?: boolean;
}

export default function SignalBadge({
  type,
  label,
  confidence,
  showConfidence = false,
}: SignalBadgeProps) {
  const config = SIGNAL_CONFIG[type] || {
    icon: Tag,
    color: "bg-slate-500/20 text-slate-300 border-slate-500/30",
  };
  const Icon = config.icon;

  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
        config.color
      )}
    >
      <Icon size={10} />
      {label}
      {showConfidence && confidence !== undefined && (
        <span className="ml-0.5 opacity-70">{Math.round(confidence * 100)}%</span>
      )}
    </span>
  );
}
