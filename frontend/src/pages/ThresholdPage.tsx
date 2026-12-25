import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiFetch, type ThresholdSimulatorResponse } from '../api';
import { Navbar } from '../components/Navbar';

export function ThresholdPage() {
  const [cutoff, setCutoff] = useState<'june' | 'july' | 'august'>(() => {
    const saved = localStorage.getItem('cp_alert_cutoff');
    return saved === 'june' || saved === 'july' || saved === 'august' ? saved : 'august';
  });
  const [threshold, setThreshold] = useState<number>(() => {
    const saved = localStorage.getItem('cp_alert_threshold');
    const parsed = saved ? parseFloat(saved) : NaN;
    return Number.isFinite(parsed) && parsed >= 0.1 && parsed <= 0.9 ? parsed : 0.35;
  });
  const [currency, setCurrency] = useState<'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP'>('TWD');
  const [costNtd, setCostNtd] = useState(500);
  const [appliedMsg, setAppliedMsg] = useState<string | null>(null);
  const [data, setData] = useState<ThresholdSimulatorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleApplyToWatchlist = () => {
    localStorage.setItem('cp_alert_threshold', String(threshold));
    localStorage.setItem('cp_alert_cutoff', cutoff);
    setAppliedMsg(`Applied ${(threshold * 100).toFixed(0)}% (${cutoff} statement) to Watchlist.`);
  };

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setError(null);
      try {
        const res = await apiFetch<ThresholdSimulatorResponse>(
          `/api/metrics/threshold?threshold=${threshold}&cutoff=${cutoff}&outreach_cost_ntd=${costNtd}`
        );
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Simulation failed');
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [cutoff, threshold, costNtd]);

  // SVG chart coordinates: X = 60..760 for threshold 0.10..0.90; Y = 220..30 for 0%..100%
  const toX = (t: number) => 60 + ((Math.min(0.9, Math.max(0.1, t)) - 0.1) / 0.8) * 700;
  const toY = (pct: number) => 220 - Math.min(1, Math.max(0, pct)) * 190;

  const recallPoints = data?.curve?.map((pt) => `${toX(pt.threshold).toFixed(1)},${toY(pt.recall).toFixed(1)}`).join(' ') || '';
  const precisionPoints = data?.curve?.map((pt) => `${toX(pt.threshold).toFixed(1)},${toY(pt.precision).toFixed(1)}`).join(' ') || '';
  const markerX = toX(threshold);

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1280px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg">Alert Threshold Planner</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Adjust the risk alert level to balance team outreach capacity and prevented losses.
            </p>
          </div>
          <div className="inline-flex bg-surface-container-lowest border border-outline rounded-sm p-1">
            {(['june', 'july', 'august'] as const).map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => {
                  setCutoff(c);
                  setAppliedMsg(null);
                }}
                className={`px-3 py-1.5 rounded-sm font-label text-label-sm capitalize ${
                  cutoff === c ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
                }`}
              >
                {c} Statement
              </button>
            ))}
          </div>
        </div>

        <section className="bg-surface-container-lowest border border-outline rounded-md p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
          <label className="flex flex-col gap-2">
            <div className="flex justify-between">
              <span className="font-label text-label-sm">Risk Alert Threshold</span>
              <span className="font-mono text-mono-md font-bold text-secondary">{(threshold * 100).toFixed(0)}%</span>
            </div>
            <input
              type="range"
              min={0.10}
              max={0.90}
              step={0.01}
              value={threshold}
              onChange={(e) => {
                setThreshold(parseFloat(e.target.value));
                setAppliedMsg(null);
              }}
              className="w-full accent-primary cursor-pointer"
            />
            <div className="flex justify-between font-mono text-body-sm text-on-surface-variant">
              <span>10% (Flag more)</span>
              <span>50% (Balanced)</span>
              <span>90% (Flag fewest)</span>
            </div>
          </label>

          <label className="flex flex-col gap-2">
            <span className="font-label text-label-sm">Estimated Outreach Cost per Account ({currency})</span>
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as 'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP')}
                aria-label="Outreach Cost Currency"
                className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md font-mono"
              >
                <option value="TWD">TWD</option>
                <option value="USD">USD</option>
                <option value="INR">INR</option>
                <option value="EUR">EUR</option>
                <option value="GBP">GBP</option>
              </select>
              <input
                type="number"
                min={0}
                step="any"
                value={costNtd}
                onChange={(e) => setCostNtd(Math.max(0, Number(e.target.value)))}
                className="flex-1 min-w-[120px] px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest font-mono"
              />
              <button
                type="button"
                onClick={handleApplyToWatchlist}
                className="px-4 py-2 rounded-sm bg-primary text-on-primary font-label text-label-sm hover:bg-on-surface-variant transition-colors"
              >
                Apply to Watchlist
              </button>
            </div>
            {appliedMsg && (
              <div className="flex items-center gap-3 text-body-sm text-success font-bold">
                <span>{appliedMsg}</span>
                <Link to="/watchlist" className="underline text-tertiary">
                  Open Watchlist →
                </Link>
              </div>
            )}
          </label>
        </section>

        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container">
            {error}
          </div>
        )}

        {data && (
          <>
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-surface-container-lowest border border-outline rounded-md p-5">
                <div className="font-label text-label-sm text-on-surface-variant">At-Risk Accounts Reached</div>
                <div className="font-display text-display-lg text-success mt-2 tabular-nums">
                  {data.defaulters_caught.toLocaleString()}
                </div>
                <div className="text-body-sm text-on-surface-variant mt-1">
                  Default catch rate: {(data.recall * 100).toFixed(1)}%
                </div>
              </div>

              <div className="bg-surface-container-lowest border border-outline rounded-md p-5">
                <div className="font-label text-label-sm text-on-surface-variant">Good Accounts Flagged</div>
                <div className="font-display text-display-lg text-secondary mt-2 tabular-nums">
                  {data.good_borrowers_flagged.toLocaleString()}
                </div>
                <div className="text-body-sm text-on-surface-variant mt-1">
                  Alert accuracy: {(data.precision * 100).toFixed(1)}%
                </div>
              </div>

              <div className="bg-surface-container-lowest border border-outline rounded-md p-5">
                <div className="font-label text-label-sm text-on-surface-variant">Total Accounts Flagged</div>
                <div className="font-display text-display-lg text-on-surface mt-2 tabular-nums">
                  {data.flagged_count.toLocaleString()}
                </div>
                <div className="text-body-sm text-on-surface-variant mt-1">
                  Out of {data.total_val_borrowers.toLocaleString()} accounts
                </div>
              </div>

              <div className="bg-surface-container-lowest border border-outline rounded-md p-5">
                <div className="font-label text-label-sm text-on-surface-variant">Estimated Outreach Budget</div>
                <div className="font-display text-display-lg text-on-surface mt-2 tabular-nums">
                  {currency} {data.total_outreach_cost_ntd.toLocaleString()}
                </div>
                <div className="text-body-sm text-on-surface-variant mt-1">
                  Unflagged defaults: {data.missed_defaulters.toLocaleString()}
                </div>
              </div>
            </section>

            {/* Outreach Tradeoff Curve */}
            <section className="bg-surface-container-lowest border border-outline rounded-md p-6 flex flex-col gap-4">
              <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-headline-md text-on-surface">
                    Defaulters Caught vs. Alert Accuracy
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Crimson line shows your selected alert level ({(threshold * 100).toFixed(0)}%)
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <span className="inline-flex items-center gap-1.5 font-label text-label-sm text-on-surface">
                    <span className="w-3 h-0.5 bg-primary inline-block" aria-hidden="true" />
                    <span>Defaulters Caught (%)</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 font-label text-label-sm text-tertiary">
                    <span className="w-3 h-0.5 bg-tertiary inline-block" aria-hidden="true" />
                    <span>Alert Accuracy (%)</span>
                  </span>
                </div>
              </header>

              <div className="w-full overflow-x-auto">
                <svg
                  viewBox="0 0 800 260"
                  className="w-full h-auto min-w-[520px]"
                  role="img"
                  aria-label="Defaulters Caught and Alert Accuracy Tradeoff Curve"
                >
                  <line x1="60" y1="30" x2="760" y2="30" stroke="#E9E0E1" strokeWidth="1" />
                  <line x1="60" y1="77.5" x2="760" y2="77.5" stroke="#E9E0E1" strokeWidth="1" />
                  <line x1="60" y1="125" x2="760" y2="125" stroke="#E9E0E1" strokeWidth="1" />
                  <line x1="60" y1="172.5" x2="760" y2="172.5" stroke="#E9E0E1" strokeWidth="1" />
                  <line x1="60" y1="220" x2="760" y2="220" stroke="#D5C5C8" strokeWidth="1" />

                  <text x="50" y="34" textAnchor="end" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">100%</text>
                  <text x="50" y="81.5" textAnchor="end" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">75%</text>
                  <text x="50" y="129" textAnchor="end" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">50%</text>
                  <text x="50" y="176.5" textAnchor="end" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">25%</text>
                  <text x="50" y="224" textAnchor="end" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">0%</text>

                  <text x="60" y="242" textAnchor="middle" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">10%</text>
                  <text x="235" y="242" textAnchor="middle" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">30%</text>
                  <text x="410" y="242" textAnchor="middle" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">50%</text>
                  <text x="585" y="242" textAnchor="middle" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">70%</text>
                  <text x="760" y="242" textAnchor="middle" fill="#4A4547" fontFamily="Source Code Pro, monospace" fontSize="11">90%</text>

                  {recallPoints && (
                    <polyline fill="none" stroke="#0D0D0F" strokeWidth="2.5" points={recallPoints} />
                  )}
                  {precisionPoints && (
                    <polyline fill="none" stroke="#1D4ED8" strokeWidth="2.5" points={precisionPoints} />
                  )}

                  <line
                    x1={markerX}
                    y1="24"
                    x2={markerX}
                    y2="220"
                    stroke="#C81E3A"
                    strokeWidth="2"
                    strokeDasharray="4 3"
                  />
                  <rect x={markerX - 24} y="6" width="48" height="20" rx="4" fill="#C81E3A" />
                  <text
                    x={markerX}
                    y="20"
                    textAnchor="middle"
                    fill="#FFFFFF"
                    fontFamily="Source Code Pro, monospace"
                    fontSize="11"
                    fontWeight="700"
                  >
                    {(threshold * 100).toFixed(0)}%
                  </text>
                </svg>
              </div>
              <p className="text-body-sm text-on-surface-variant">
                Note: Estimates are based on historical review accounts and may be slightly optimistic.
              </p>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
