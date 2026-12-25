import { type FormEvent, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { apiFetch, type BorrowerDetailResponse, type CaseOut } from '../api';
import { Navbar } from '../components/Navbar';

interface ChatMsg {
  role: 'user' | 'assistant';
  text: string;
}

function cleanDriverText(sentence: string): string {
  // Remove technical "SHAP +0.123" suffix so analysts see clean banking risk drivers
  return sentence.replace(/,?\s*SHAP\s*[+-]?\d+(\.\d+)?/gi, '');
}

function formatPayStatus(code: number): string {
  if (code === -2) return 'No Spend';
  if (code === -1) return 'Paid in Full';
  if (code === 0) return 'Min Paid';
  return `${code}m Late`;
}

export function BorrowerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [detail, setDetail] = useState<BorrowerDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Case workflow state
  const [caseStatus, setCaseStatus] = useState<'open' | 'contacted' | 'closed'>('open');
  const [caseNote, setCaseNote] = useState('');
  const [caseSaving, setCaseSaving] = useState(false);
  const [caseSavedMsg, setCaseSavedMsg] = useState<string | null>(null);

  // Risk Assistant chat state
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await apiFetch<BorrowerDetailResponse>(`/api/borrowers/${id}`);
        if (!cancelled) {
          setDetail(res);
          setCaseStatus(res.case.status);
          setCaseNote(res.case.note);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to load account details');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const handleSaveCase = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setCaseSaving(true);
    setCaseSavedMsg(null);
    try {
      const updated = await apiFetch<CaseOut>(`/api/borrowers/${detail.borrower_id}/case`, {
        method: 'PATCH',
        body: JSON.stringify({ status: caseStatus, note: caseNote }),
      });
      setDetail({ ...detail, case: updated });
      setCaseSavedMsg('Case saved');
    } catch (err) {
      setCaseSavedMsg(err instanceof Error ? err.message : 'Unable to save case');
    } finally {
      setCaseSaving(false);
    }
  };

  const sendChat = async (text: string) => {
    if (!detail || !text.trim()) return;
    setChatError(null);
    const userMsg: ChatMsg = { role: 'user', text: text.trim() };
    setMessages((prev) => [...prev, userMsg]);
    setChatInput('');
    setChatLoading(true);
    try {
      const res = await apiFetch<{ borrower_id: number; reply: string }>(
        `/api/borrowers/${detail.borrower_id}/chat`,
        {
          method: 'POST',
          body: JSON.stringify({ message: userMsg.text }),
        }
      );
      setMessages((prev) => [...prev, { role: 'assistant', text: res.reply }]);
    } catch (err) {
      setChatError(err instanceof Error ? err.message : 'Assistant request failed');
    } finally {
      setChatLoading(false);
    }
  };

  const isManual = detail?.source === 'manual';
  const cutoffs = isManual ? (['june', 'july'] as const) : (['june', 'july', 'august'] as const);
  const recentMonths = (() => {
    const now = new Date();
    return Array.from({ length: 4 }, (_, idx) => {
      const d = new Date(now.getFullYear(), now.getMonth() - (3 - idx), 1);
      return d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' });
    });
  })();
  const monthLabels = isManual ? recentMonths : ['April', 'May', 'June', 'July', 'August'];

  const augPrimary =
    detail?.scores.find((s) => s.cutoff_month === 'august' && s.model_name === detail.primary_model) ||
    detail?.scores.find((s) => s.cutoff_month === 'july' && s.model_name === detail.primary_model);
  const augTimeline =
    detail?.scores.find((s) => s.cutoff_month === 'august' && s.model_name === 'gru') ||
    detail?.scores.find((s) => s.cutoff_month === 'july' && s.model_name === 'gru');
  const maxBillOrPay = detail
    ? Math.max(1, ...detail.snapshots.flatMap((s) => [Math.abs(s.bill_amt_ntd), Math.abs(s.pay_amt_ntd)]))
    : 1;

  const handleToggleWatch = async () => {
    if (!detail) return;
    try {
      const res = await apiFetch<{ borrower_id: number; is_watched: boolean }>(
        `/api/borrowers/${detail.borrower_id}/watch`,
        { method: 'PATCH' }
      );
      setDetail({ ...detail, is_watched: res.is_watched });
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <Navbar />

      <main className="flex-1 w-full max-w-[1280px] mx-auto px-6 py-8 flex flex-col gap-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              to="/watchlist"
              className="px-3 py-1.5 rounded-sm border border-outline bg-surface-container-lowest font-label text-label-sm hover:bg-surface-container-low"
            >
              ← Back to Watchlist
            </Link>
            <h1 className="font-headline text-headline-lg text-on-surface">
              Account #{id} — Credit &amp; Repayment Review
            </h1>
          </div>
          {detail && (
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleToggleWatch}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm border font-label text-label-sm transition-colors ${
                  detail.is_watched
                    ? 'bg-secondary-container border-secondary/40 text-secondary'
                    : 'bg-surface-container-lowest border-outline text-on-surface hover:bg-surface-container-low'
                }`}
              >
                <span className="material-symbols-outlined text-[18px]">
                  {detail.is_watched ? 'bookmark_added' : 'bookmark_add'}
                </span>
                <span>{detail.is_watched ? 'On Watch' : 'Keep on Watch'}</span>
              </button>
              <span className="font-mono text-mono-md px-3 py-1.5 rounded-sm bg-surface-container-lowest border border-outline">
                Credit Limit: {detail.currency} {detail.limit_bal_ntd.toLocaleString()}
              </span>
            </div>
          )}
        </div>

        {loading && <div className="p-8 text-center text-on-surface-variant">Loading account...</div>}
        {error && (
          <div className="p-4 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container">
            {error}
          </div>
        )}

        {detail && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Left 8 cols: Risk Trend, Statements, Drivers */}
            <div className="lg:col-span-8 flex flex-col gap-6">
              {/* Risk Trend */}
              <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-headline-md">
                    {isManual ? 'Default Risk Trend (Recent Cycles)' : 'Default Risk Trend (June → August)'}
                  </h2>
                  <span className="text-body-sm text-on-surface-variant">
                    Early-warning probability by statement cycle
                  </span>
                </div>

                <div className={`grid grid-cols-1 ${isManual ? 'sm:grid-cols-2' : 'sm:grid-cols-3'} gap-4`}>
                  {cutoffs.map((c) => {
                    const pScore = detail.scores.find(
                      (s) => s.cutoff_month === c && s.model_name === detail.primary_model
                    );
                    const cycleLabel = isManual
                      ? c === 'june'
                        ? `${recentMonths[2]} Statement`
                        : `${recentMonths[3]} Statement`
                      : `${c} Statement`;
                    return (
                      <div key={c} className="p-4 rounded-sm bg-surface-container-low border border-outline flex flex-col gap-2">
                        <div className="flex items-center justify-between">
                          <span className="font-label text-label-sm uppercase text-on-surface-variant">
                            {cycleLabel}
                          </span>
                          {pScore?.change_flag && (
                            <span className="px-2 py-0.5 rounded-sm bg-warning-container text-on-warning-container text-body-sm font-bold">
                              Sudden Drop
                            </span>
                          )}
                        </div>
                        <div className="font-display text-headline-lg text-on-surface tabular-nums">
                          {pScore ? `${(pScore.score * 100).toFixed(1)}%` : '—'}
                        </div>
                        <div className="text-body-sm text-on-surface-variant">
                          {pScore && pScore.score >= 0.5 ? 'Elevated default risk' : 'Moderate / low risk'}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Bill and Payment Chart */}
              <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-headline-md">
                    Monthly Statements &amp; Payments ({detail.currency})
                  </h2>
                  <span className="text-body-sm text-on-surface-variant">
                    {detail.snapshots.length}-month billing cycle overview
                  </span>
                </div>
                <div className="w-full overflow-x-auto">
                  {(() => {
                    const chartW = 720;
                    const chartH = 230;
                    const padL = 72;
                    const padR = 20;
                    const padT = 18;
                    const baseLineY = 175;
                    const plotH = baseLineY - padT;
                    const plotW = chartW - padL - padR;
                    const stepW = plotW / Math.max(1, detail.snapshots.length);
                    const formatNtdAxis = (v: number) => {
                      if (v === 0) return '0';
                      if (v >= 1000) return `${Math.round(v / 1000)}k`;
                      return `${Math.round(v)}`;
                    };
                    const ticks = [0, 0.25, 0.5, 0.75, 1];

                    return (
                      <svg
                        viewBox={`0 0 ${chartW} ${chartH}`}
                        className="w-full h-auto min-w-[480px]"
                        role="img"
                        aria-label="Monthly Statement Balance and Payment Received in NT$"
                      >
                        {ticks.map((t) => {
                          const y = baseLineY - t * plotH;
                          return (
                            <g key={t}>
                              <line
                                x1={padL}
                                y1={y}
                                x2={chartW - padR}
                                y2={y}
                                stroke={t === 0 ? '#D5C5C8' : '#E9E0E1'}
                                strokeWidth={t === 0 ? 1.5 : 1}
                              />
                              <text
                                x={padL - 8}
                                y={y + 4}
                                textAnchor="end"
                                fill="#4A4547"
                                fontFamily="Source Code Pro, monospace"
                                fontSize="11"
                              >
                                {`${detail.currency} ${formatNtdAxis(t * maxBillOrPay)}`}
                              </text>
                            </g>
                          );
                        })}

                        {detail.snapshots.map((sn, idx) => {
                          const cx = padL + idx * stepW + stepW / 2;
                          const billVal = Math.max(0, sn.bill_amt_ntd);
                          const payVal = Math.max(0, sn.pay_amt_ntd);
                          const billH = Math.max(2, (billVal / maxBillOrPay) * plotH);
                          const payH = Math.max(2, (payVal / maxBillOrPay) * plotH);
                          const barW = 18;
                          const gap = 4;

                          return (
                            <g key={sn.month_name}>
                              <rect
                                x={cx - barW - gap / 2}
                                y={baseLineY - billH}
                                width={barW}
                                height={billH}
                                rx="2"
                                fill="#0D0D0F"
                              >
                                <title>{`${sn.month_name} Statement Balance: ${detail.currency} ${sn.bill_amt_ntd.toLocaleString()}`}</title>
                              </rect>
                              <rect
                                x={cx + gap / 2}
                                y={baseLineY - payH}
                                width={barW}
                                height={payH}
                                rx="2"
                                fill="#1D4ED8"
                              >
                                <title>{`${sn.month_name} Payment Received: ${detail.currency} ${sn.pay_amt_ntd.toLocaleString()}`}</title>
                              </rect>
                              <text
                                x={cx}
                                y={baseLineY + 18}
                                textAnchor="middle"
                                fill="#0D0D0F"
                                fontFamily="Lato, sans-serif"
                                fontSize="12"
                                fontWeight="700"
                              >
                                {isManual && idx < recentMonths.length
                                  ? recentMonths[idx]
                                  : sn.month_name.slice(0, 3).replace(/^\w/, (c) => c.toUpperCase())}
                              </text>
                              <text
                                x={cx}
                                y={baseLineY + 34}
                                textAnchor="middle"
                                fill="#4A4547"
                                fontFamily="Lato, sans-serif"
                                fontSize="10.5"
                              >
                                {formatPayStatus(sn.pay_status)}
                              </text>
                            </g>
                          );
                        })}
                      </svg>
                    );
                  })()}
                </div>
                <div className="flex items-center gap-6 text-body-sm text-on-surface-variant">
                  <span className="flex items-center gap-2">
                    <span className="w-3 h-3 bg-primary inline-block rounded-sm" /> Statement Balance ({detail.currency})
                  </span>
                  <span className="flex items-center gap-2">
                    <span className="w-3 h-3 bg-tertiary inline-block rounded-sm" /> Payment Received ({detail.currency})
                  </span>
                </div>
              </section>

              {/* Key Risk Drivers & Monthly Focus */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-headline text-headline-md">Key Risk Drivers</h2>
                    {augPrimary && (
                      <span className="font-mono text-body-sm text-on-surface-variant">
                        Aug Risk: {(augPrimary.score * 100).toFixed(1)}%
                      </span>
                    )}
                  </div>
                  <ul className="flex flex-col gap-2 text-body-md">
                    {augPrimary?.shap_factors?.map((f, idx) => (
                      <li key={idx} className="p-2.5 rounded-sm bg-surface-container-low border border-outline-variant">
                        {cleanDriverText(f.sentence)}
                      </li>
                    )) || <li className="text-on-surface-variant">No risk drivers recorded.</li>}
                  </ul>
                </section>

                <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-headline text-headline-md">Monthly Risk Weight</h2>
                  </div>
                  <p className="text-body-sm text-on-surface-variant">
                    Shows which billing months carried the most weight in the recent payment assessment.
                  </p>
                  <div className="flex flex-col gap-2">
                    {augTimeline?.attention_weights?.slice(0, monthLabels.length).map((w, idx) => (
                      <div key={idx} className="flex items-center gap-3">
                        <span className="w-20 shrink-0 font-label text-label-sm">{monthLabels[idx]}</span>
                        <div className="flex-1 h-3 bg-surface-container rounded-sm overflow-hidden">
                          <div
                            className="h-full bg-secondary"
                            style={{ width: `${Math.round(w * 100)}%` }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono text-body-sm tabular-nums">
                          {(w * 100).toFixed(1)}%
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            </div>

            {/* Right 4 cols: Case Management + Risk Assistant */}
            <div className="lg:col-span-4 flex flex-col gap-6">
              <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-4">
                <h2 className="font-headline text-headline-md">Case Management</h2>
                <form onSubmit={handleSaveCase} className="flex flex-col gap-3">
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm">Case Status</span>
                    <select
                      value={caseStatus}
                      onChange={(e) => setCaseStatus(e.target.value as 'open' | 'contacted' | 'closed')}
                      className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md"
                    >
                      <option value="open">Open</option>
                      <option value="contacted">Contacted</option>
                      <option value="closed">Closed</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-label text-label-sm">Analyst Notes</span>
                    <textarea
                      rows={3}
                      value={caseNote}
                      onChange={(e) => setCaseNote(e.target.value)}
                      placeholder="Record customer outreach notes..."
                      className="px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md"
                    />
                  </label>
                  <div className="flex items-center justify-end gap-2">
                    <button
                      type="submit"
                      disabled={caseSaving}
                      className="px-4 py-2 rounded-sm bg-primary text-on-primary font-label text-label-sm hover:bg-on-surface-variant disabled:opacity-50"
                    >
                      {caseSaving ? 'Saving...' : 'Save Case'}
                    </button>
                  </div>
                  {caseSavedMsg && <p className="text-body-sm text-success font-bold">{caseSavedMsg}</p>}
                </form>
              </section>

              <section className="bg-surface-container-lowest border border-outline rounded-md p-5 flex flex-col gap-3 flex-1">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-headline-md">Risk Assistant</h2>
                </div>
                <p className="text-body-sm text-on-surface-variant">
                  Ask about Account #{detail.borrower_id}'s repayment history, credit risk drivers, or draft an outreach email.
                </p>

                <div className="flex flex-wrap gap-1.5">
                  {[
                    'Summarize key risk drivers',
                    'Show risk trend',
                    'Draft an outreach email',
                  ].map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendChat(q)}
                      className="px-2.5 py-1 rounded-sm bg-surface-container-low border border-outline text-body-sm hover:bg-surface-container"
                    >
                      {q}
                    </button>
                  ))}
                </div>

                <div className="flex-1 min-h-[200px] max-h-[320px] overflow-y-auto border border-outline-variant rounded-sm p-3 bg-surface-container-low flex flex-col gap-2.5">
                  {messages.length === 0 && (
                    <p className="text-body-sm text-on-surface-variant">
                      Ask a question about Account #{detail.borrower_id}'s statements, payment standing, or risk drivers.
                    </p>
                  )}
                  {messages.map((m, idx) => (
                    <div
                      key={idx}
                      className={`p-2.5 rounded-sm text-body-sm whitespace-pre-wrap break-words ${
                        m.role === 'user'
                          ? 'bg-primary text-on-primary self-end max-w-[85%]'
                          : 'bg-surface-container-lowest border border-outline text-on-surface self-start max-w-[95%]'
                      }`}
                    >
                      {m.text}
                    </div>
                  ))}
                  {chatLoading && <div className="text-body-sm text-on-surface-variant">Thinking...</div>}
                </div>

                {chatError && <p className="text-body-sm text-secondary font-bold">{chatError}</p>}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    sendChat(chatInput);
                  }}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    placeholder="Ask about this account..."
                    className="flex-1 px-3 py-2 rounded-sm border border-outline bg-surface-container-lowest text-body-md"
                  />
                  <button
                    type="submit"
                    disabled={chatLoading || !chatInput.trim()}
                    className="px-3.5 py-2 rounded-sm bg-primary text-on-primary font-label text-label-sm disabled:opacity-40"
                  >
                    Send
                  </button>
                </form>
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
