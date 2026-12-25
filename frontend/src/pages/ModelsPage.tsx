import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { Navbar } from '../components/Navbar';

interface MetricBlock {
  pr_auc: number;
  recall_at_10pct: number;
  brier_score: number;
}

interface ModelsApiResponse {
  frozen: {
    primary_model: string;
    primary_model_version: string;
    ensemble_w_gru: number;
    ensemble_w_xgb: number;
  };
  gru_3seed_val_spread: Record<
    string,
    { pr_auc_mean: number; pr_auc_std: number; recall_at_10pct_mean: number; recall_at_10pct_std: number }
  >;
  test: Record<
    string,
    {
      models: Record<string, { all_test: MetricBlock; not_yet_late_test: MetricBlock }>;
    }
  >;
}

export function ModelsPage() {
  const [data, setData] = useState<ModelsApiResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ModelsApiResponse>('/api/metrics/models')
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load model metrics'));
  }, []);

  const cutoffs = ['june', 'july', 'august'] as const;
  const modelKeys = ['logistic_regression', 'xgboost', 'gru', 'ensemble'] as const;

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1320px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col gap-1">
          <h1 className="font-headline text-headline-lg">Model Comparison (Read-Only Final Test Results)</h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Evaluated once on the held-out test split (n = 4,500) after freezing all model choices on validation.
          </p>
        </div>

        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container">
            {error}
          </div>
        )}

        {data && (
          <>
            <div className="bg-surface-container-lowest border border-outline rounded-md p-4 flex flex-wrap gap-6 font-mono text-mono-md">
              <span>
                Primary Model: <strong>{data.frozen.primary_model}</strong> ({data.frozen.primary_model_version})
              </span>
              <span>
                Ensemble (comparison only): {data.frozen.ensemble_w_gru} GRU + {data.frozen.ensemble_w_xgb} XGBoost
              </span>
            </div>

            <section className="bg-surface-container-lowest border border-outline rounded-md overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-on-surface-variant">
                      <th className="px-5 py-3">Cutoff</th>
                      <th className="px-5 py-3">Model</th>
                      <th className="px-5 py-3">All PR-AUC</th>
                      <th className="px-5 py-3">All Recall@10%</th>
                      <th className="px-5 py-3">All Brier</th>
                      <th className="px-5 py-3">NYL PR-AUC</th>
                      <th className="px-5 py-3">NYL Recall@10%</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant text-body-md font-mono">
                    {cutoffs.map((c) =>
                      modelKeys.map((m) => {
                        const row = data.test[c].models[m];
                        return (
                          <tr key={`${c}-${m}`} className="hover:bg-surface-container-low/50">
                            <td className="px-5 py-3 capitalize font-body font-bold">{c}</td>
                            <td className="px-5 py-3">{m}</td>
                            <td className="px-5 py-3 tabular-nums">{row.all_test.pr_auc.toFixed(4)}</td>
                            <td className="px-5 py-3 tabular-nums">{row.all_test.recall_at_10pct.toFixed(4)}</td>
                            <td className="px-5 py-3 tabular-nums">{row.all_test.brier_score.toFixed(4)}</td>
                            <td className="px-5 py-3 tabular-nums">{row.not_yet_late_test.pr_auc.toFixed(4)}</td>
                            <td className="px-5 py-3 tabular-nums">
                              {row.not_yet_late_test.recall_at_10pct.toFixed(4)}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
