export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

export function getToken(): string | null {
  return localStorage.getItem('cp_token');
}

export function getUserEmail(): string {
  return localStorage.getItem('cp_email') || 'analyst@creditpulse.dev';
}

export function setAuthSession(token: string, email: string) {
  localStorage.setItem('cp_token', token);
  localStorage.setItem('cp_email', email);
}

export function clearAuthSession() {
  localStorage.removeItem('cp_token');
  localStorage.removeItem('cp_email');
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && !path.startsWith('/api/auth/')) {
    clearAuthSession();
    window.location.href = '/login';
    throw new Error('Session expired');
  }
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export interface WatchlistItem {
  borrower_id: number;
  limit_bal_ntd: number;
  currency: string;
  is_watched: boolean;
  source: string;
  model_name: string;
  model_version: string;
  cutoff_month: string;
  score: number;
  not_yet_late: boolean;
  change_flag: boolean;
  case_status: 'open' | 'contacted' | 'closed';
}

export interface WatchlistResponse {
  items: WatchlistItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface SnapshotOut {
  month_index: number;
  month_name: string;
  pay_status: number;
  bill_amt_ntd: number;
  pay_amt_ntd: number;
  utilization_ratio: number | null;
  pay_to_bill_ratio: number | null;
  no_previous_bill: boolean | null;
  bill_change_pct: number | null;
  pay_to_limit_ratio: number | null;
}

export interface ShapFactor {
  feature: string;
  value: number;
  shap_value: number;
  sentence: string;
}

export interface ScoreDetailOut {
  model_name: string;
  model_version: string;
  cutoff_month: string;
  score: number;
  change_flag: boolean;
  attention_weights: number[] | null;
  attention_label: string | null;
  shap_factors: ShapFactor[] | null;
  shap_label: string | null;
}

export interface CaseOut {
  status: 'open' | 'contacted' | 'closed';
  note: string;
  analyst_id: number | null;
  updated_at: string;
}

export interface BorrowerDetailResponse {
  borrower_id: number;
  limit_bal_ntd: number;
  currency: string;
  is_watched: boolean;
  source: string;
  primary_model: string;
  primary_model_version: string;
  not_yet_late_june: boolean;
  not_yet_late_july: boolean;
  not_yet_late_august: boolean;
  snapshots: SnapshotOut[];
  scores: ScoreDetailOut[];
  case: CaseOut;
}

export interface ManualMonthInput {
  bill_amt: number;
  pay_amt: number;
  pay_status: number;
}

export interface CreateBorrowerRequest {
  currency: 'TWD' | 'USD' | 'INR' | 'EUR' | 'GBP';
  limit_bal: number;
  months: ManualMonthInput[];
}

export interface ThresholdSimulatorResponse {
  split: string;
  cutoff_month: string;
  model_name: string;
  model_version: string;
  threshold: number;
  outreach_cost_ntd: number;
  total_val_borrowers: number;
  flagged_count: number;
  defaulters_caught: number;
  good_borrowers_flagged: number;
  missed_defaulters: number;
  precision: number;
  recall: number;
  total_outreach_cost_ntd: number;
  curve: Array<{ threshold: number; recall: number; precision: number }>;
  note: string;
}
