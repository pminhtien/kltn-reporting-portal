import { Navigate, Route, Routes } from 'react-router-dom';
import { AdminRoute, LoginRoute, ReportsRoute } from './auth/RouteGuard';
import MainLayout from './layouts/MainLayout';
import OverviewPage from './pages/OverviewPage';
import PlaceholderPage from './pages/PlaceholderPage';
import EtlManagementPage from './pages/EtlManagementPage';

export default function App() {
  return <Routes>
    <Route path="/login" element={<LoginRoute />} />
    <Route path="/reports" element={<ReportsRoute />} />
    <Route element={<AdminRoute />}>
      <Route element={<MainLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/source" element={<PlaceholderPage title="Dữ liệu nguồn" />} />
        <Route path="/data-mart" element={<PlaceholderPage title="Data Mart" />} />
        <Route path="/etl" element={<EtlManagementPage />} />
        <Route path="/quality" element={<PlaceholderPage title="Kiểm thử dữ liệu" />} />
        <Route path="/logs" element={<PlaceholderPage title="Nhật ký hệ thống" />} />
        <Route path="/settings" element={<PlaceholderPage title="Cấu hình" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Route>
  </Routes>;
}
