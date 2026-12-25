import { useEffect, useState } from 'react';
import { apiFetch, type ThresholdSimulatorResponse } from '../api';
import { Navbar } from '../components/Navbar';

export function ThresholdPage() {
  const [cutoff, setCutoff] = useState<'june' | 'july' | 'august'>('august');
  const [threshold, setThreshold] = useState(0.35);
  const [costNtd, setCostNtd] = useState(500);
  const [data, setData] = useState<ThresholdSimulatorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1280px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg">Alert Threshold Planner</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Adjust the risk cutoff to balance early default outreach coverage against team workload and cost.
            </p>
          </div>
          <div className="inline-flex bg-surface-container-lowest border border-outline rounded-sm p-1">
            {(['june', 'july', 'august'] as const).map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setCutoff(c)}
                className={`px-3 py-1.5 rounded-sm font-label text-label-sm capitalize ${
                  cutoff === c ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
                }`}
              >
                {c} Statement
              </button>
            ))}
          </div>
        </div>

        <div className="px-4 py-3 rounded-sm bg-warning-container border border-warning/40 text-on-warning-container text-body-md">
          <strong>Planning Note:</strong> Estimates are based on historical review accounts and may be slightly optimistic in live collections.
        </div>

        <section className="bg-surface-container-lowest border border-outline rounded-md p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
          <label className="flex flex-col gap-2">
            <div className="flex justify-between">
              <span className="font-label text-label-sm">Risk Alert Threshold</span>
              <span className="font-mono text-mono-md font-bold">{(threshold * 100).toFixed(0)}%</span>
            </div>
            <input
              type="range"
              min={0.05}
              max={0.95}
              step={0.01}
              value={threshold}
              onChange={(e) => setThreshold(parseFloat(e.target.value))}
              className="w-full accent-primary"
            />
          </label>

          <label className="flex flex-col gap-2">
            <span className="font-label text-label-sm">Estimated Outreach Cost per Account (NT$)</span>
            <input
              type="number"
              min={0}
              step={50}
              value={costNtd}
              onChange={(e) => setCostNtd(Math.max(0, Number(e.target.value)))}
              className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest font-mono"
            />
          </label>
        </section>

        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container">
            {error}
          </div>
        )}

        {data && (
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
                NT$ {data.total_outreach_cost_ntd.toLocaleString()}
              </div>
              <div className="text-body-sm text-on-surface-variant mt-1">
                Unflagged defaults: {data.missed_defaulters.toLocaleString()}
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
