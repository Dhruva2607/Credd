import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiFetch, type WatchlistResponse } from '../api';
import { Navbar } from '../components/Navbar';

export function WatchlistPage() {
  const [cutoff, setCutoff] = useState<'june' | 'july' | 'august'>('august');
  const [search, setSearch] = useState('');
  const [caseStatus, setCaseStatus] = useState<string>('');
  const [notYetLate, setNotYetLate] = useState<string>('');
  const [changeFlag, setChangeFlag] = useState<string>('');
  const [sortBy, setSortBy] = useState<'score' | 'borrower_id' | 'limit_bal_ntd'>('score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);

  const [data, setData] = useState<WatchlistResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({
          cutoff,
          sort_by: sortBy,
          sort_dir: sortDir,
          page: String(page),
          page_size: '20',
        });
        if (search.trim()) params.set('search', search.trim());
        if (caseStatus) params.set('case_status', caseStatus);
        if (notYetLate !== '') params.set('not_yet_late', notYetLate);
        if (changeFlag !== '') params.set('change_flag', changeFlag);

        const res = await apiFetch<WatchlistResponse>(`/api/watchlist?${params.toString()}`);
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load watchlist');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [cutoff, search, caseStatus, notYetLate, changeFlag, sortBy, sortDir, page]);

  const statusBadge = (status: string) => {
    if (status === 'closed') return 'bg-success-container text-on-success-container border-success/30';
    if (status === 'contacted') return 'bg-tertiary-container text-on-tertiary-container border-tertiary/30';
    return 'bg-warning-container text-on-warning-container border-warning/30';
  };

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1320px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Risk Watchlist</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Test-split borrowers only. Review calibrated scores, change flags, and case workflow.
            </p>
          </div>

          <div
            className="inline-flex items-center bg-surface-container-lowest border border-outline rounded-sm p-1 self-start sm:self-auto"
            role="group"
            aria-label="Statement Cycle"
          >
            {(['june', 'july', 'august'] as const).map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => {
                  setCutoff(c);
                  setPage(1);
                }}
                className={`px-3 py-1.5 rounded-sm font-label text-label-sm capitalize transition-colors ${
                  cutoff === c
                    ? 'bg-primary text-on-primary'
                    : 'bg-transparent text-on-surface-variant hover:text-on-surface'
                }`}
              >
                {c} Cutoff
              </button>
            ))}
          </div>
        </div>

        {/* Filters Bar */}
        <section className="bg-surface-container-lowest border border-outline rounded-md p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search borrower ID..."
            className="px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md focus:border-outline-strong"
          />

          <select
            value={caseStatus}
            onChange={(e) => {
              setCaseStatus(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
          >
            <option value="">All Case Statuses</option>
            <option value="open">Open</option>
            <option value="contacted">Contacted</option>
            <option value="closed">Closed</option>
          </select>

          <select
            value={notYetLate}
            onChange={(e) => {
              setNotYetLate(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
          >
            <option value="">All Delinquency States</option>
            <option value="true">Not Yet Late Only</option>
            <option value="false">Already Late</option>
          </select>

          <select
            value={changeFlag}
            onChange={(e) => {
              setChangeFlag(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
          >
            <option value="">All Change Flags</option>
            <option value="true">Sharp Repay Drop Flagged</option>
            <option value="false">No Drop Flag</option>
          </select>

          <div className="flex gap-2">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'score' | 'borrower_id' | 'limit_bal_ntd')}
              className="flex-1 px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
            >
              <option value="score">Sort: Risk Score</option>
              <option value="limit_bal_ntd">Sort: Credit Limit</option>
              <option value="borrower_id">Sort: Borrower ID</option>
            </select>
            <button
              type="button"
              onClick={() => setSortDir(sortDir === 'desc' ? 'asc' : 'desc')}
              className="px-3 py-2 rounded-sm border border-outline bg-surface-container-low font-mono text-mono-md"
              title="Toggle sort direction"
            >
              {sortDir.toUpperCase()}
            </button>
          </div>
        </section>

        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container">
            {error}
          </div>
        )}

        {/* Watchlist Table */}
        <section className="bg-surface-container-lowest border border-outline rounded-md overflow-hidden">
          <div className="px-5 py-3.5 border-b border-outline flex items-center justify-between">
            <span className="font-title text-title-sm text-on-surface">
              {data ? `${data.total.toLocaleString()} Test Borrowers` : 'Loading...'}
            </span>
            {data?.items[0] && (
              <span className="font-mono text-mono-md text-on-surface-variant">
                Model: {data.items[0].model_name} ({data.items[0].model_version}) · {cutoff}
              </span>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-on-surface-variant">
                  <th className="px-5 py-3">Borrower ID</th>
                  <th className="px-5 py-3">Credit Limit</th>
                  <th className="px-5 py-3">Default Risk</th>
                  <th className="px-5 py-3">Delinquency</th>
                  <th className="px-5 py-3">Change Flag</th>
                  <th className="px-5 py-3">Case Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant text-body-md">
                {loading && (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-on-surface-variant">
                      Loading watchlist...
                    </td>
                  </tr>
                )}
                {!loading && data?.items.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-on-surface-variant">
                      No matching test borrowers found.
                    </td>
                  </tr>
                )}
                {!loading &&
                  data?.items.map((row) => (
                    <tr key={row.borrower_id} className="hover:bg-surface-container-low/60 transition-colors">
                      <td className="px-5 py-3.5 font-mono text-mono-md font-medium">
                        #{row.borrower_id}
                      </td>
                      <td className="px-5 py-3.5 font-mono text-mono-md tabular-nums">
                        {row.currency} {row.limit_bal_ntd.toLocaleString()}
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2">
                          <span
                            className={`font-mono text-mono-md font-bold tabular-nums ${
                              row.score >= 0.5 ? 'text-secondary' : 'text-on-surface'
                            }`}
                          >
                            {(row.score * 100).toFixed(1)}%
                          </span>
                          <span className="text-body-sm text-on-surface-variant">
                            ({row.model_name} {row.model_version})
                          </span>
                        </div>
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-sm text-body-sm font-bold border ${
                            row.not_yet_late
                              ? 'bg-surface-container text-on-surface border-outline'
                              : 'bg-secondary-container text-on-secondary-container border-secondary/30'
                          }`}
                        >
                          {row.not_yet_late ? 'Not Yet Late' : 'Prior Delay'}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        {row.change_flag ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-sm bg-warning-container text-on-warning-container text-body-sm font-bold">
                            Sharp Drop
                          </span>
                        ) : (
                          <span className="text-on-surface-variant text-body-sm">—</span>
                        )}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2.5 py-0.5 rounded-sm text-body-sm font-bold capitalize border ${statusBadge(
                            row.case_status
                          )}`}
                        >
                          {row.case_status}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Link
                          to={`/borrowers/${row.borrower_id}`}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-sm border border-outline-strong bg-surface-container-lowest hover:bg-primary hover:text-on-primary font-label text-label-sm transition-colors"
                        >
                          Inspect
                        </Link>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>

          {data && (
            <div className="px-5 py-3.5 border-t border-outline flex items-center justify-between bg-surface-container-low">
              <span className="text-body-sm text-on-surface-variant">
                Page {data.page} of {data.total_pages}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-3 py-1.5 rounded-sm border border-outline bg-surface-container-lowest font-label text-label-sm disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  className="px-3 py-1.5 rounded-sm border border-outline bg-surface-container-lowest font-label text-label-sm disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
