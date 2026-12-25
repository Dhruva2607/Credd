import { type FormEvent, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  apiFetch,
  type BorrowerDetailResponse,
  type CreateBorrowerRequest,
  type ManualMonthInput,
  type WatchlistResponse,
} from '../api';
import { Navbar } from '../components/Navbar';

const DEFAULT_MONTHS: ManualMonthInput[] = [
  { bill_amt: 15000, pay_amt: 5000, pay_status: 0 },
  { bill_amt: 18000, pay_amt: 2000, pay_status: 0 },
  { bill_amt: 22000, pay_amt: 1000, pay_status: 1 },
  { bill_amt: 25000, pay_amt: 0, pay_status: 2 },
];
const MONTH_NAMES = ['April', 'May', 'June', 'July'];

export function WatchlistPage() {
  const [cutoff, setCutoff] = useState<'june' | 'july' | 'august'>(() => {
    const saved = localStorage.getItem('cp_alert_cutoff');
    return saved === 'june' || saved === 'july' || saved === 'august' ? saved : 'august';
  });
  const [appliedThreshold, setAppliedThreshold] = useState<number | null>(() => {
    const saved = localStorage.getItem('cp_alert_threshold');
    const parsed = saved ? parseFloat(saved) : NaN;
    return Number.isFinite(parsed) && parsed > 0 && parsed < 1 ? parsed : null;
  });
  const [watchedOnly, setWatchedOnly] = useState(false);
  const [search, setSearch] = useState('');
  const [caseStatus, setCaseStatus] = useState<string>('');
  const [notYetLate, setNotYetLate] = useState<string>('');
  const [changeFlag, setChangeFlag] = useState<string>('');
  const [sortBy, setSortBy] = useState<'score' | 'borrower_id' | 'limit_bal_ntd'>('score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [refreshTick, setRefreshTick] = useState(0);

  const [data, setData] = useState<WatchlistResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add Account Modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [newCurrency, setNewCurrency] = useState<'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP'>('TWD');
  const [newLimit, setNewLimit] = useState(50000);
  const [newMonths, setNewMonths] = useState<ManualMonthInput[]>(DEFAULT_MONTHS);
  const [addError, setAddError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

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
        if (watchedOnly) params.set('watched_only', 'true');
        if (search.trim()) params.set('search', search.trim());
        if (caseStatus) params.set('case_status', caseStatus);
        if (notYetLate !== '') params.set('not_yet_late', notYetLate);
        if (changeFlag !== '') params.set('change_flag', changeFlag);
        if (appliedThreshold !== null) params.set('min_score', String(appliedThreshold));

        const res = await apiFetch<WatchlistResponse>(`/api/borrowers?${params.toString()}`);
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to load watchlist');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [cutoff, watchedOnly, search, caseStatus, notYetLate, changeFlag, sortBy, sortDir, page, appliedThreshold, refreshTick]);

  const handleToggleWatch = async (borrowerId: number) => {
    try {
      const res = await apiFetch<{ borrower_id: number; is_watched: boolean }>(
        `/api/borrowers/${borrowerId}/watch`,
        { method: 'PATCH' }
      );
      setData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items
                .map((item) =>
                  item.borrower_id === borrowerId ? { ...item, is_watched: res.is_watched } : item
                )
                .filter((item) => (!watchedOnly ? true : item.is_watched)),
            }
          : prev
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update watch status');
    }
  };

  const handleCreateAccount = async (e: FormEvent) => {
    e.preventDefault();
    setAddError(null);
    if (newLimit <= 0) {
      setAddError('Credit limit must be greater than 0.');
      return;
    }
    setAdding(true);
    try {
      const payload: CreateBorrowerRequest = {
        currency: newCurrency,
        limit_bal: newLimit,
        months: newMonths,
      };
      await apiFetch<BorrowerDetailResponse>('/api/borrowers', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setShowAddModal(false);
      setWatchedOnly(true);
      setPage(1);
      setRefreshTick((t) => t + 1);
    } catch (err) {
      setAddError(err instanceof Error ? err.message : 'Failed to create account');
    } finally {
      setAdding(false);
    }
  };

  const statusBadge = (status: string) => {
    if (status === 'closed') return 'bg-success-container text-on-success-container border-success/30';
    if (status === 'contacted') return 'bg-tertiary-container text-on-tertiary-container border-tertiary/30';
    return 'bg-warning-container text-on-warning-container border-warning/30';
  };

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1280px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="font-headline text-headline-lg text-on-surface">Risk Watchlist</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Review high-risk cardholder accounts, track repayment health, and manage early outreach.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* All Accounts | On Watch Toggle */}
            <div className="inline-flex items-center bg-surface-container-lowest border border-outline rounded-sm p-1">
              <button
                type="button"
                onClick={() => {
                  setWatchedOnly(false);
                  setPage(1);
                }}
                className={`px-3 py-1.5 rounded-sm font-label text-label-sm transition-colors ${
                  !watchedOnly ? 'bg-primary text-on-primary' : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                All Accounts
              </button>
              <button
                type="button"
                onClick={() => {
                  setWatchedOnly(true);
                  setPage(1);
                }}
                className={`px-3 py-1.5 rounded-sm font-label text-label-sm transition-colors ${
                  watchedOnly ? 'bg-secondary text-on-secondary' : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                On Watch
              </button>
            </div>

            {/* Statement Cycle */}
            <div
              className="inline-flex items-center bg-surface-container-lowest border border-outline rounded-sm p-1"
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
                  {c} Statement
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => {
                setAddError(null);
                setShowAddModal(true);
              }}
              className="px-3.5 py-2 rounded-sm bg-primary text-on-primary font-label text-label-sm hover:bg-on-surface-variant transition-colors"
            >
              + Add Account
            </button>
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
            placeholder="Search account ID..."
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
            <option value="">All Payment Standing</option>
            <option value="true">Current (No Past Due)</option>
            <option value="false">Prior Delinquency</option>
          </select>

          <select
            value={changeFlag}
            onChange={(e) => {
              setChangeFlag(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
          >
            <option value="">All Repayment Signals</option>
            <option value="true">Sudden Repayment Drop</option>
            <option value="false">Steady Repayment</option>
          </select>

          <div className="flex gap-2 min-w-0">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'score' | 'borrower_id' | 'limit_bal_ntd')}
              className="min-w-0 flex-1 px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md"
            >
              <option value="score">Sort: Default Risk</option>
              <option value="limit_bal_ntd">Sort: Credit Limit</option>
              <option value="borrower_id">Sort: Account ID</option>
            </select>
            <button
              type="button"
              onClick={() => setSortDir(sortDir === 'desc' ? 'asc' : 'desc')}
              className="shrink-0 px-3 py-2 rounded-sm border border-outline bg-surface-container-low font-mono text-mono-md"
              title="Toggle sort direction"
            >
              {sortDir === 'desc' ? '↓ Desc' : '↑ Asc'}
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
          <div className="px-5 py-3.5 border-b border-outline flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="font-title text-title-sm text-on-surface">
                {data ? `${data.total.toLocaleString()} Monitored Accounts` : 'Loading...'}
              </span>
              {appliedThreshold !== null && (
                <span className="inline-flex items-center gap-2 px-2.5 py-1 rounded-sm bg-secondary-container border border-secondary/30 text-on-secondary-container text-body-sm font-bold">
                  <span>Alert Threshold: ≥ {(appliedThreshold * 100).toFixed(0)}%</span>
                  <button
                    type="button"
                    onClick={() => {
                      localStorage.removeItem('cp_alert_threshold');
                      localStorage.removeItem('cp_alert_cutoff');
                      setAppliedThreshold(null);
                      setPage(1);
                    }}
                    className="underline hover:text-secondary"
                  >
                    Clear
                  </button>
                </span>
              )}
            </div>
            <span className="text-body-sm text-on-surface-variant capitalize">
              {cutoff} Statement Cycle
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline font-label text-label-sm text-on-surface-variant">
                  <th className="px-4 py-3 w-12">Watch</th>
                  <th className="px-5 py-3">Account ID</th>
                  <th className="px-5 py-3">Credit Limit</th>
                  <th className="px-5 py-3">Estimated Default Risk</th>
                  <th className="px-5 py-3">Payment Standing</th>
                  <th className="px-5 py-3">Repayment Signal</th>
                  <th className="px-5 py-3">Case Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant text-body-md">
                {loading && (
                  <tr>
                    <td colSpan={8} className="px-5 py-8 text-center text-on-surface-variant">
                      Loading accounts...
                    </td>
                  </tr>
                )}
                {!loading && data?.items.length === 0 && (
                  <tr>
                    <td colSpan={8} className="px-5 py-8 text-center text-on-surface-variant">
                      {watchedOnly ? 'No accounts currently on watch.' : 'No matching accounts found.'}
                    </td>
                  </tr>
                )}
                {!loading &&
                  data?.items.map((row) => (
                    <tr key={row.borrower_id} className="hover:bg-surface-container-low/60 transition-colors">
                      <td className="px-4 py-3.5">
                        <button
                          type="button"
                          onClick={() => handleToggleWatch(row.borrower_id)}
                          title={row.is_watched ? 'Remove from watch' : 'Keep on watch'}
                          className={`p-1.5 rounded-sm border transition-colors ${
                            row.is_watched
                              ? 'bg-secondary-container border-secondary/40 text-secondary'
                              : 'bg-surface-container-lowest border-outline text-on-surface-variant hover:text-on-surface'
                          }`}
                        >
                          <span className="material-symbols-outlined text-[18px]">
                            {row.is_watched ? 'bookmark_added' : 'bookmark_add'}
                          </span>
                        </button>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-mono-md font-medium">
                        <div className="flex items-center gap-2">
                          <span>#{row.borrower_id}</span>
                          {row.source === 'manual' && (
                            <span className="px-1.5 py-0.5 rounded-sm bg-tertiary-container text-on-tertiary-container text-[11px] font-bold">
                              Manual
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-mono-md tabular-nums">
                        {row.currency} {row.limit_bal_ntd.toLocaleString()}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`font-mono text-mono-md font-bold tabular-nums ${
                            row.score >= (appliedThreshold ?? 0.5) ? 'text-secondary' : 'text-on-surface'
                          }`}
                        >
                          {(row.score * 100).toFixed(1)}%
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-sm text-body-sm font-bold border ${
                            row.not_yet_late
                              ? 'bg-surface-container text-on-surface border-outline'
                              : 'bg-secondary-container text-on-secondary-container border-secondary/30'
                          }`}
                        >
                          {row.not_yet_late ? 'Current' : 'Past Due History'}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        {row.change_flag ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-sm bg-warning-container text-on-warning-container text-body-sm font-bold">
                            Sudden Drop
                          </span>
                        ) : (
                          <span className="text-on-surface-variant text-body-sm">Steady</span>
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
                          Review Account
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

      {/* + Add Account Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-primary/40 flex items-center justify-center p-4">
          <div className="w-full max-w-2xl bg-surface-container-lowest border border-outline rounded-md p-6 flex flex-col gap-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-outline pb-3">
              <div>
                <h2 className="font-headline text-headline-md">Add Account &amp; Keep on Watch</h2>
                <p className="text-body-sm text-on-surface-variant">
                  Enter 4 months of statement history to calculate default risk and pin to your watchlist.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="px-2.5 py-1 rounded-sm border border-outline text-body-sm hover:bg-surface-container-low"
              >
                ✕
              </button>
            </div>

            {addError && (
              <div className="p-3 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container text-body-sm">
                {addError}
              </div>
            )}

            <form onSubmit={handleCreateAccount} className="flex flex-col gap-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm">Currency</span>
                  <select
                    value={newCurrency}
                    onChange={(e) => setNewCurrency(e.target.value as 'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP')}
                    className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md"
                  >
                    <option value="TWD">TWD (NT$)</option>
                    <option value="USD">USD ($)</option>
                    <option value="INR">INR (₹)</option>
                    <option value="EUR">EUR (€)</option>
                    <option value="GBP">GBP (£)</option>
                  </select>
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm">Credit Limit ({newCurrency})</span>
                  <input
                    type="number"
                    min={1}
                    step={100}
                    value={newLimit}
                    onChange={(e) => setNewLimit(Number(e.target.value))}
                    required
                    className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest font-mono"
                  />
                </label>
              </div>

              <div className="flex flex-col gap-2">
                <span className="font-label text-label-sm">4-Month Billing &amp; Payment History</span>
                <div className="grid grid-cols-12 gap-2 text-body-sm font-bold text-on-surface-variant px-1">
                  <span className="col-span-2">Month</span>
                  <span className="col-span-3">Statement Bill</span>
                  <span className="col-span-3">Payment Made</span>
                  <span className="col-span-4">Payment Standing</span>
                </div>
                {newMonths.map((m, idx) => (
                  <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                    <span className="col-span-2 font-label text-label-sm">{MONTH_NAMES[idx]}</span>
                    <input
                      type="number"
                      value={m.bill_amt}
                      onChange={(e) => {
                        const copy = [...newMonths];
                        copy[idx] = { ...copy[idx], bill_amt: Number(e.target.value) };
                        setNewMonths(copy);
                      }}
                      className="col-span-3 px-2.5 py-1.5 rounded-sm border border-outline font-mono text-body-sm"
                    />
                    <input
                      type="number"
                      min={0}
                      value={m.pay_amt}
                      onChange={(e) => {
                        const copy = [...newMonths];
                        copy[idx] = { ...copy[idx], pay_amt: Math.max(0, Number(e.target.value)) };
                        setNewMonths(copy);
                      }}
                      className="col-span-3 px-2.5 py-1.5 rounded-sm border border-outline font-mono text-body-sm"
                    />
                    <select
                      value={m.pay_status}
                      onChange={(e) => {
                        const copy = [...newMonths];
                        copy[idx] = { ...copy[idx], pay_status: Number(e.target.value) };
                        setNewMonths(copy);
                      }}
                      className="col-span-4 px-2 py-1.5 rounded-sm border border-outline text-body-sm bg-surface-container-lowest"
                    >
                      <option value={-2}>No Spend (-2)</option>
                      <option value={-1}>Paid in Full (-1)</option>
                      <option value={0}>Min Paid (0)</option>
                      <option value={1}>1 Month Past Due (1)</option>
                      <option value={2}>2 Months Past Due (2)</option>
                      <option value={3}>3 Months Past Due (3)</option>
                      <option value={4}>4+ Months Past Due (4)</option>
                    </select>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-end gap-3 pt-2 border-t border-outline">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-sm border border-outline font-label text-label-sm hover:bg-surface-container-low"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={adding}
                  className="px-4 py-2 rounded-sm bg-primary text-on-primary font-label text-label-sm hover:bg-on-surface-variant disabled:opacity-50"
                >
                  {adding ? 'Scoring & Saving...' : 'Score & Keep on Watch'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
