import { Navigate, Route, Routes } from 'react-router-dom';
import { AdminRoute, LoginRoute, ReportsRoute } from './auth/RouteGuard';
import MainLayout from './layouts/MainLayout';
import OverviewPage from './pages/OverviewPage';
import EtlManagementPage from './pages/EtlManagementPage';
import DataMartPage from './pages/DataMartPage';
import DataQualityPage from './pages/DataQualityPage';
import SourceDataPage from './pages/SourceDataPage';
import SystemLogsPage from './pages/SystemLogsPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return <Routes>
    <Route path="/login" element={<LoginRoute />} />
    <Route path="/reports" element={<ReportsRoute />} />
    <Route element={<AdminRoute />}>
      <Route element={<MainLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/source" element={<SourceDataPage />} />
        <Route path="/data-mart" element={<DataMartPage />} />
        <Route path="/etl" element={<EtlManagementPage />} />
        <Route path="/quality" element={<DataQualityPage />} />
        <Route path="/logs" element={<SystemLogsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Route>
  </Routes>;
}
