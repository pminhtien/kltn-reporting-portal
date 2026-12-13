import { Navigate } from 'react-router-dom';
import LoginPage from '../pages/LoginPage';
import ReportViewerPage from '../pages/ReportViewerPage';
import { readSession } from './session';

export function LoginRoute() {
  return readSession()
    ? <Navigate to="/reports" replace />
    : <LoginPage />;
}

export function ReportsRoute() {
  const session = readSession();
  return session
    ? <ReportViewerPage session={session} />
    : <Navigate to="/login" replace />;
}

export function AdminRoute() {
  return readSession()
    ? <Navigate to="/reports" replace />
    : <Navigate to="/login" replace />;
}
