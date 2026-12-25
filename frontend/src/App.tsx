import type { ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { getToken } from './api';
import { AddAccountPage } from './pages/AddAccountPage';
import { BorrowerDetailPage } from './pages/BorrowerDetailPage';
import { LoginPage } from './pages/LoginPage';
import { ThresholdPage } from './pages/ThresholdPage';
import { WatchlistPage } from './pages/WatchlistPage';

function RequireAuth({ children }: { children: ReactNode }) {
  if (!getToken()) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/watchlist"
          element={
            <RequireAuth>
              <WatchlistPage />
            </RequireAuth>
          }
        />
        <Route
          path="/borrowers/:id"
          element={
            <RequireAuth>
              <BorrowerDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/threshold"
          element={
            <RequireAuth>
              <ThresholdPage />
            </RequireAuth>
          }
        />
        <Route
          path="/add-account"
          element={
            <RequireAuth>
              <AddAccountPage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to="/watchlist" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
