import { type FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiFetch, setAuthSession } from '../api';

interface AuthRes {
  access_token: string;
  token_type: string;
  user: { id: number; email: string };
}

export function LoginPage() {
  const navigate = useNavigate();
  const [isSignUp, setIsSignUp] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || password.length < 6) {
      setError('Enter a valid analyst email and a password of at least 6 characters.');
      return;
    }
    setLoading(true);
    try {
      const endpoint = isSignUp ? '/api/auth/signup' : '/api/auth/login';
      const data = await apiFetch<AuthRes>(endpoint, {
        method: 'POST',
        body: JSON.stringify({ email: email.trim(), password }),
      });
      setAuthSession(data.access_token, data.user.email);
      navigate('/watchlist');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-surface text-on-surface font-body antialiased min-h-screen flex items-center justify-center p-6">
      <main className="w-full max-w-[1040px] bg-surface-container-lowest border border-outline rounded-md grid grid-cols-1 lg:grid-cols-12 overflow-hidden">
        {/* Left Panel: Branding */}
        <section
          aria-label="CreditPulse Overview"
          className="lg:col-span-6 bg-surface-container-low border-b lg:border-b-0 lg:border-r border-outline p-8 lg:p-12 flex flex-col justify-between gap-10"
        >
          <div className="flex flex-col gap-6">
            <div className="flex items-center gap-3">
              <span
                className="w-9 h-9 rounded-sm bg-primary text-on-primary flex items-center justify-center"
                aria-hidden="true"
              >
                <span className="material-symbols-outlined text-[20px]">monitoring</span>
              </span>
              <span className="font-headline text-headline-md text-on-surface">CreditPulse</span>
            </div>

            <div className="flex flex-col gap-3">
              <h1 className="font-display text-display-lg text-on-surface">
                Early Default Warning System
              </h1>
              <p className="font-body text-body-md text-on-surface-variant max-w-prose">
                Monitor borrower repayment health, prioritize outreach, and manage early-intervention cases.
              </p>
            </div>

            <div className="pt-2">
              <span className="inline-flex items-center gap-2 px-3 py-1.5 rounded-sm bg-surface-container-lowest border border-outline font-mono text-mono-md text-on-surface">
                <span className="material-symbols-outlined text-[16px] text-secondary" aria-hidden="true">
                  verified
                </span>
                <span>Credit Risk Operations</span>
              </span>
            </div>
          </div>

          <div className="border-t border-outline pt-6 grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">Daily Review</span>
              <span className="font-title text-title-sm text-on-surface">Priority Accounts</span>
            </div>
            <div className="flex flex-col gap-1">
              <span className="font-label text-label-sm text-on-surface-variant">Customer Outreach</span>
              <span className="font-title text-title-sm text-on-surface">Actions &amp; Notes</span>
            </div>
          </div>
        </section>

        {/* Right Panel: Auth Form */}
        <section aria-label="Analyst Authentication" className="lg:col-span-6 p-8 lg:p-12 flex flex-col justify-center">
          <div className="w-full max-w-sm mx-auto flex flex-col gap-6">
            <header className="flex flex-col gap-1">
              <h2 className="font-headline text-headline-lg text-on-surface">
                {isSignUp ? 'Create Account' : 'Sign In'}
              </h2>
              <p className="font-body text-body-md text-on-surface-variant">
                {isSignUp
                  ? 'Register an analyst workspace profile.'
                  : 'Sign in to review borrower accounts and manage outreach.'}
              </p>
            </header>

            {error && (
              <div
                role="alert"
                className="px-3.5 py-2.5 rounded-sm bg-secondary-container border border-secondary text-on-secondary-container flex items-center gap-2"
              >
                <span className="material-symbols-outlined text-[18px] text-secondary" aria-hidden="true">
                  error
                </span>
                <span className="font-body text-body-sm text-on-secondary-container">{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
              <label className="flex flex-col gap-1.5">
                <span className="font-label text-label-sm text-on-surface">Analyst email</span>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@creditpulse.dev"
                  required
                  className="w-full px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md text-on-surface placeholder:text-on-surface-variant/40 focus:border-outline-strong focus:ring-1 focus:ring-primary"
                />
              </label>

              <label className="flex flex-col gap-1.5">
                <span className="font-label text-label-sm text-on-surface">Password</span>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  required
                  className="w-full px-3 py-2 rounded-sm bg-surface-container-lowest border border-outline text-body-md text-on-surface placeholder:text-on-surface-variant/40 focus:border-outline-strong focus:ring-1 focus:ring-primary"
                />
              </label>

              {!isSignUp && (
                <button
                  type="button"
                  onClick={() => {
                    setEmail('analyst@creditpulse.dev');
                    setPassword('CreditPulseDemo2026!');
                  }}
                  className="self-start text-body-sm text-on-surface-variant hover:text-on-surface underline"
                >
                  Use demo analyst credentials
                </button>
              )}

              <button
                type="submit"
                disabled={loading}
                className="mt-2 w-full inline-flex items-center justify-center px-4 py-2.5 rounded-sm bg-primary text-on-primary font-label text-label-lg transition-colors hover:bg-on-surface-variant disabled:opacity-60"
              >
                {loading ? 'Please wait...' : isSignUp ? 'Create Account' : 'Sign In'}
              </button>
            </form>

            <div className="pt-4 border-t border-outline-variant flex items-center justify-center gap-1.5">
              <span className="font-body text-body-sm text-on-surface-variant">
                {isSignUp ? 'Already have an account?' : "Don't have an account?"}
              </span>
              <button
                type="button"
                onClick={() => {
                  setIsSignUp(!isSignUp);
                  setError(null);
                }}
                className="font-label text-label-sm text-tertiary hover:underline rounded-sm"
              >
                {isSignUp ? 'Sign in' : 'Sign up'}
              </button>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
