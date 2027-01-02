"use client";

import { useMemo, useState } from "react";
import type { CountItem } from "@/lib/api";

/** Rounds the axis maximum up to 1, 2, 2.5 or 5 times a power of ten. */
function niceMax(value: number): number {
  if (value <= 4) return 4;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((s) => s * power >= value) ?? 10;
  return step * power;
}

function shortYear(label: string): string {
  return /^\d{4}$/.test(label) ? `'${label.slice(2)}` : label;
}

/** Minimum index gap between x-axis labels so text does not overlap. */
function axisLabelStep(count: number): number {
  if (count <= 10) return 1;
  if (count <= 20) return 2;
  if (count <= 35) return 5;
  if (count <= 50) return 6;
  if (count <= 70) return 8;
  return 10;
}

function axisTicks(data: CountItem[], step: number): Array<{ index: number; label: string }> {
  if (data.length === 0) return [];
  const ticks: Array<{ index: number; label: string }> = [];
  for (let i = 0; i < data.length; i += step) {
    ticks.push({ index: i, label: shortYear(data[i].label) });
  }
  const last = data.length - 1;
  if (ticks[ticks.length - 1]?.index !== last) {
    ticks.push({ index: last, label: shortYear(data[last].label) });
  }
  return ticks;
}

const PX_PER_BAR = 10;

/** Single-series column chart for values over years, with tooltip and table view. */
export function ColumnChart({
  title,
  unit,
  data,
  tone = "primary",
}: {
  title: string;
  unit: string;
  data: CountItem[];
  tone?: "primary" | "sage";
}) {
  const barClass = tone === "sage" ? "bar bar-series-sage" : "bar bar-series-primary";
  const [active, setActive] = useState<number | null>(null);
  const max = niceMax(Math.max(0, ...data.map((d) => d.count)));
  const peak = data.reduce((best, d, i) => (d.count > data[best].count ? i : best), 0);
  const dense = data.length > 10;
  const labelStep = axisLabelStep(data.length);
  const plotWidth = dense ? Math.max(data.length * PX_PER_BAR, 320) : undefined;

  const ticks = useMemo(() => axisTicks(data, labelStep), [data, labelStep]);
  const tablePageSize = 12;
  const [tablePage, setTablePage] = useState(1);
  const tablePages = Math.max(1, Math.ceil(data.length / tablePageSize));
  const safeTablePage = Math.min(tablePage, tablePages);
  const tableSlice = data.slice((safeTablePage - 1) * tablePageSize, safeTablePage * tablePageSize);
  const activePoint = active !== null ? data[active] : null;

  return (
    <section className="panel chart-panel">
      <h2>{title}</h2>
      {data.length === 0 ? (
        <p className="muted">No data in the imported page.</p>
      ) : (
        <>
          <div className="chart-readout" aria-live="polite">
            {activePoint ? (
              <>
                <strong>{activePoint.count.toLocaleString("en-US")}</strong> {unit} in {activePoint.label}
              </>
            ) : (
              <span className="muted">Hover or focus a bar for values</span>
            )}
          </div>
          <div className={`chart ${dense ? "chart-dense" : ""}`}>
            <div className="y-axis" aria-hidden="true">
              <span>{max.toLocaleString("en-US")}</span>
              <span>{Math.round(max / 2).toLocaleString("en-US")}</span>
              <span>0</span>
            </div>
            <div className="plot-scroll">
              <div className="plot-block" style={plotWidth ? { width: plotWidth } : undefined}>
                <div className={`plot ${dense ? "plot-dense" : ""}`}>
                  {data.map((d, i) => (
                    <div
                      key={d.label}
                      className={`column ${active === i ? "is-active" : ""}`}
                      tabIndex={0}
                      aria-label={`${d.label}: ${d.count} ${unit}`}
                      onMouseEnter={() => setActive(i)}
                      onMouseLeave={() => setActive(null)}
                      onFocus={() => setActive(i)}
                      onBlur={() => setActive(null)}
                    >
                      <div className={barClass} style={{ height: `${(d.count / max) * 100}%` }}>
                        {!dense && i === peak && d.count > 0 && active !== i && (
                          <span className="value">{d.count.toLocaleString("en-US")}</span>
                        )}
                      </div>
                      {!dense && i % labelStep === 0 && (
                        <span className="x-label">{shortYear(d.label)}</span>
                      )}
                    </div>
                  ))}
                </div>
                {dense && (
                  <div className="x-axis-ticks" aria-hidden="true">
                    {ticks.map((tick) => (
                      <span
                        key={tick.index}
                        className="x-tick"
                        style={{ left: `${data.length === 1 ? 50 : (tick.index / (data.length - 1)) * 100}%` }}
                      >
                        {tick.label}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
          <details
            onToggle={(e) => {
              if ((e.target as HTMLDetailsElement).open) setTablePage(1);
            }}
          >
            <summary>Show table</summary>
            <table className="chart-table">
              <thead>
                <tr>
                  <th>Year</th>
                  <th className="num">{unit}</th>
                </tr>
              </thead>
              <tbody>
                {tableSlice.map((d) => (
                  <tr key={d.label}>
                    <td>{d.label}</td>
                    <td className="num">{d.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {tablePages > 1 && (
              <ChartTablePager page={safeTablePage} total={tablePages} onPage={setTablePage} />
            )}
          </details>
        </>
      )}
    </section>
  );
}

function ChartTablePager({
  page,
  total,
  onPage,
}: {
  page: number;
  total: number;
  onPage: (p: number) => void;
}) {
  return (
    <nav className="chart-table-pager" aria-label="Chart table pages">
      <button type="button" className="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span className="muted">
        Page {page} of {total}
      </span>
      <button type="button" className="secondary" disabled={page >= total} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </nav>
  );
}

/** Ranked list with horizontal bars; every value is printed, so no tooltip is needed. */
export function RankedBars({
  title,
  data,
  tone = "primary",
}: {
  title: string;
  data: CountItem[];
  tone?: "primary" | "sage";
}) {
  const fillClass = tone === "sage" ? "fill fill-sage" : "fill";
  const max = Math.max(1, ...data.map((d) => d.count));
  return (
    <section className="panel">
      <h2>{title}</h2>
      {data.length === 0 && <p className="muted">No data.</p>}
      <ul className="ranked">
        {data.map((d) => (
          <li key={d.label}>
            <span>{d.label}</span>
            <div className="track">
              <div className={fillClass} style={{ width: `${(d.count / max) * 100}%` }} />
              <span>{d.count}</span>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}