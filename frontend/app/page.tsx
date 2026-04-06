"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getDeals, type DealFilters } from "./api";
import { Crosshair, LayoutGrid, List, Radio } from "lucide-react";
import clsx from "clsx";
import StatsBar from "./components/StatsBar";
import ScoreChart from "./components/ScoreChart";
import DealCard from "./components/DealCard";
import DealTable from "./components/DealTable";
import Filters from "./components/Filters";

export default function DashboardPage() {
  const [filters, setFilters] = useState<DealFilters>({ per_page: 24 });
  const [view, setView] = useState<"grid" | "table">("grid");

  const { data, isLoading } = useQuery({
    queryKey: ["deals", filters],
    queryFn: () => getDeals(filters),
  });

  function handleSort(column: string) {
    setFilters((prev) => ({
      ...prev,
      sort_by: column,
      sort_order: prev.sort_by === column && prev.sort_order === "desc" ? "asc" : "desc",
      page: 1,
    }));
  }

  function handlePageChange(page: number) {
    setFilters((prev) => ({ ...prev, page }));
  }

  function handleApplyFilters(f: DealFilters) {
    setFilters({ ...f, per_page: filters.per_page, page: 1 });
  }

  return (
    <div className="flex min-h-screen flex-col">
      {/* Header */}
      <header className="sticky top-0 z-50 border-b border-border bg-surface/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between px-4 py-3">
          <div className="flex items-center gap-3">
            <Crosshair size={22} className="text-highlight" />
            <h1 className="text-lg font-bold tracking-tight text-foreground">Deal Hunter</h1>
          </div>
          <div className="flex items-center gap-4">
            {/* View toggle */}
            <div className="flex items-center rounded-md border border-border bg-background">
              <button
                onClick={() => setView("grid")}
                className={clsx(
                  "rounded-l-md p-1.5 transition-colors",
                  view === "grid" ? "bg-accent text-highlight" : "text-muted-dark hover:text-foreground"
                )}
              >
                <LayoutGrid size={16} />
              </button>
              <button
                onClick={() => setView("table")}
                className={clsx(
                  "rounded-r-md p-1.5 transition-colors",
                  view === "table" ? "bg-accent text-highlight" : "text-muted-dark hover:text-foreground"
                )}
              >
                <List size={16} />
              </button>
            </div>

            {/* Live indicator */}
            <div className="flex items-center gap-2 rounded-full border border-score-green/30 bg-score-green/10 px-3 py-1">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-score-green opacity-75" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-score-green" />
              </span>
              <span className="text-xs font-medium text-score-green">Scanning...</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="mx-auto flex w-full max-w-[1600px] flex-1 gap-4 px-4 py-4">
        {/* Sidebar */}
        <aside className="hidden w-64 shrink-0 lg:block">
          <Filters filters={filters} onApply={handleApplyFilters} />
        </aside>

        {/* Content */}
        <div className="flex min-w-0 flex-1 flex-col gap-4">
          <StatsBar />
          <ScoreChart />

          {/* Mobile filters toggle */}
          <div className="lg:hidden">
            <details className="group">
              <summary className="cursor-pointer rounded-lg border border-border bg-surface px-4 py-2 text-sm font-medium text-muted transition-colors hover:text-foreground">
                <span className="ml-1">Filters</span>
              </summary>
              <div className="mt-2">
                <Filters filters={filters} onApply={handleApplyFilters} />
              </div>
            </details>
          </div>

          {/* Deals */}
          {view === "grid" ? (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
                {isLoading && !data
                  ? Array.from({ length: 8 }).map((_, i) => (
                      <div
                        key={i}
                        className="h-64 animate-pulse rounded-lg border border-border bg-surface"
                      />
                    ))
                  : data?.deals.map((deal) => <DealCard key={deal.id} deal={deal} />)}
              </div>
              {data && data.deals.length === 0 && (
                <div className="py-16 text-center text-sm text-muted-dark">
                  No deals match your filters.
                </div>
              )}
              {/* Simple pagination for grid */}
              {data && data.total_pages > 1 && (
                <div className="flex items-center justify-center gap-2 py-4">
                  <button
                    onClick={() => handlePageChange((data.page || 1) - 1)}
                    disabled={(data.page || 1) <= 1}
                    className="rounded-md border border-border px-3 py-1 text-sm text-muted transition-colors hover:bg-surface hover:text-foreground disabled:opacity-30"
                  >
                    Previous
                  </button>
                  <span className="text-xs text-muted-dark">
                    Page {data.page} of {data.total_pages}
                  </span>
                  <button
                    onClick={() => handlePageChange((data.page || 1) + 1)}
                    disabled={(data.page || 1) >= data.total_pages}
                    className="rounded-md border border-border px-3 py-1 text-sm text-muted transition-colors hover:bg-surface hover:text-foreground disabled:opacity-30"
                  >
                    Next
                  </button>
                </div>
              )}
            </>
          ) : (
            <DealTable
              data={data}
              filters={filters}
              onSort={handleSort}
              onPageChange={handlePageChange}
              isLoading={isLoading}
            />
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-border px-4 py-3">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between text-xs text-muted-dark">
          <span>Deal Hunter v0.1.0</span>
          <span className="flex items-center gap-1.5">
            <Radio size={10} />
            {data?.total ?? 0} deals tracked
          </span>
        </div>
      </footer>
    </div>
  );
}
