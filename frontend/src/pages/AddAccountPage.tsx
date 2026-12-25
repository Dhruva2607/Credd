import { type FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  apiFetch,
  type BorrowerDetailResponse,
  type CreateBorrowerRequest,
  type ManualMonthInput,
} from '../api';
import { Navbar } from '../components/Navbar';

const DEFAULT_MONTHS: ManualMonthInput[] = [
  { bill_amt: 15000, pay_amt: 5000, pay_status: 0 },
  { bill_amt: 18000, pay_amt: 2000, pay_status: 0 },
  { bill_amt: 22000, pay_amt: 1000, pay_status: 1 },
  { bill_amt: 25000, pay_amt: 0, pay_status: 2 },
];
function getRecentMonthLabels(count = 4): string[] {
  const labels: string[] = [];
  const now = new Date();
  for (let i = count - 1; i >= 0; i--) {
    const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
    labels.push(d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' }));
  }
  return labels;
}

const MONTH_NAMES = getRecentMonthLabels(4);

export function AddAccountPage() {
  const navigate = useNavigate();
  const [currency, setCurrency] = useState<'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP'>('TWD');
  const [limitBal, setLimitBal] = useState(50000);
  const [months, setMonths] = useState<ManualMonthInput[]>(DEFAULT_MONTHS);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (limitBal <= 0) {
      setError('Credit limit must be greater than 0.');
      return;
    }
    setSubmitting(true);
    try {
      const payload: CreateBorrowerRequest = {
        currency,
        limit_bal: limitBal,
        months,
      };
      const created = await apiFetch<BorrowerDetailResponse>('/api/borrowers', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      navigate(`/borrowers/${created.borrower_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create account');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[900px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-col gap-1">
          <h1 className="font-headline text-headline-lg text-on-surface">Add Account &amp; Keep on Watch</h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Enter 4 months of statement history to calculate default risk and pin the account to your watchlist.
          </p>
        </div>

        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container text-body-md">
            {error}
          </div>
        )}

        <section className="bg-surface-container-lowest border border-outline rounded-md p-6">
          <form onSubmit={handleSubmit} className="flex flex-col gap-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <label className="flex flex-col gap-1.5">
                <span className="font-label text-label-sm">Currency</span>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value as 'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP')}
                  className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md"
                >
                  <option value="TWD">TWD (NT$)</option>
                  <option value="USD">USD ($)</option>
                  <option value="INR">INR (₹)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                </select>
              </label>

              <label className="flex flex-col gap-1.5">
                <span className="font-label text-label-sm">Credit Limit ({currency})</span>
                <input
                  type="number"
                  min={1}
                  step="any"
                  value={limitBal}
                  onChange={(e) => setLimitBal(Number(e.target.value))}
                  required
                  className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest font-mono"
                />
              </label>
            </div>

            <div className="flex flex-col gap-3">
              <span className="font-label text-label-sm">4-Month Billing &amp; Payment History (Most Recent 4 Cycles)</span>
              <div className="grid grid-cols-12 gap-3 text-body-sm font-bold text-on-surface-variant px-1">
                <span className="col-span-3">Billing Month</span>
                <span className="col-span-3">Statement Bill</span>
                <span className="col-span-3">Payment Made</span>
                <span className="col-span-3">Payment Standing</span>
              </div>
              {months.map((m, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-3 items-center">
                  <span className="col-span-3 font-label text-label-sm">{MONTH_NAMES[idx]}</span>
                  <input
                    type="number"
                    value={m.bill_amt}
                    onChange={(e) => {
                      const copy = [...months];
                      copy[idx] = { ...copy[idx], bill_amt: Number(e.target.value) };
                      setMonths(copy);
                    }}
                    className="col-span-3 px-3 py-2 rounded-sm border border-outline font-mono text-body-md"
                  />
                  <input
                    type="number"
                    min={0}
                    value={m.pay_amt}
                    onChange={(e) => {
                      const copy = [...months];
                      copy[idx] = { ...copy[idx], pay_amt: Math.max(0, Number(e.target.value)) };
                      setMonths(copy);
                    }}
                    className="col-span-3 px-3 py-2 rounded-sm border border-outline font-mono text-body-md"
                  />
                  <select
                    value={m.pay_status}
                    onChange={(e) => {
                      const copy = [...months];
                      copy[idx] = { ...copy[idx], pay_status: Number(e.target.value) };
                      setMonths(copy);
                    }}
                    className="col-span-3 px-3 py-2 rounded-sm border border-outline text-body-md bg-surface-container-lowest"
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

            <div className="flex items-center justify-end gap-3 pt-4 border-t border-outline">
              <button
                type="button"
                onClick={() => navigate('/watchlist')}
                className="px-4 py-2 rounded-sm border border-outline font-label text-label-sm hover:bg-surface-container-low"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-5 py-2.5 rounded-sm bg-primary text-on-primary font-label text-label-sm hover:bg-on-surface-variant disabled:opacity-50"
              >
                {submitting ? 'Scoring & Saving...' : 'Score & Keep on Watch'}
              </button>
            </div>
          </form>
        </section>
      </main>
    </div>
  );
}
