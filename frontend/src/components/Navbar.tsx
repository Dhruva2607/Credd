import { Link, useLocation, useNavigate } from 'react-router-dom';
import { clearAuthSession, getUserEmail } from '../api';

export function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const email = getUserEmail();
  const initials = email.slice(0, 2).toUpperCase();

  const navLinks = [
    { to: '/watchlist', label: 'Watchlist' },
    { to: '/threshold', label: 'Alert Thresholds' },
    { to: '/add-account', label: 'Add Account' },
  ];

  const handleLogout = () => {
    clearAuthSession();
    navigate('/login');
  };

  return (
    <header className="bg-surface-container-lowest border-b border-outline sticky top-0 z-30">
      <div className="max-w-[1280px] mx-auto px-6 h-16 flex items-center justify-between gap-6">
        <div className="flex items-center gap-8">
          <Link
            to="/watchlist"
            className="flex items-center gap-2.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary rounded-sm"
          >
            <span
              className="w-7 h-7 rounded-sm bg-primary text-on-primary flex items-center justify-center"
              aria-hidden="true"
            >
              <span className="material-symbols-outlined text-[18px]">monitoring</span>
            </span>
            <span className="font-headline text-headline-md text-on-surface">CreditPulse</span>
          </Link>

          <nav aria-label="Primary Navigation" className="hidden md:flex items-center gap-1">
            {navLinks.map((item) => {
              const active = location.pathname.startsWith(item.to);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`px-3 py-2 rounded-sm font-label text-label-sm transition-colors ${
                    active
                      ? 'bg-surface-container-low border border-outline-strong text-on-surface'
                      : 'border border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low'
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-4">
          <div className="hidden sm:flex items-center gap-2.5">
            <span
              className="w-8 h-8 rounded-full bg-primary text-on-primary font-label text-label-sm flex items-center justify-center"
              aria-hidden="true"
            >
              {initials}
            </span>
            <div className="flex flex-col">
              <span className="font-label text-label-sm text-on-surface leading-tight">{email}</span>
              <span className="font-body text-body-sm text-on-surface-variant leading-tight">
                Credit Risk Analyst
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bg-surface-container-lowest text-on-surface border border-outline-strong font-label text-label-sm transition-colors hover:bg-surface-container-low"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              logout
            </span>
            <span>Logout</span>
          </button>
        </div>
      </div>
    </header>
  );
}
