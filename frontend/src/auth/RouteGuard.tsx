import { Navigate, Outlet } from 'react-router-dom';
import LoginPage from '../pages/LoginPage';
import ReportViewerPage from '../pages/ReportViewerPage';
import { readSession } from './session';

export function LoginRoute() {
  const session = readSession();
  if (session?.role === 'DATA_ADMIN') return <Navigate to="/" replace />;
  if (session?.role === 'REPORT_VIEWER') return <Navigate to="/reports" replace />;
  return <LoginPage />;
}

export function ReportsRoute() {
  const session = readSession();
  return session?.role === 'REPORT_VIEWER'
    ? <ReportViewerPage session={session} />
    : <Navigate to="/login" replace />;
}

export function AdminRoute() {
  const session = readSession();
  if (session?.role === 'DATA_ADMIN') return <Outlet />;
  if (session?.role === 'REPORT_VIEWER') return <Navigate to="/reports" replace />;
  return <Navigate to="/login" replace />;
}
