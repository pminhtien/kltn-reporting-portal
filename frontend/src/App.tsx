import { Route, Routes } from 'react-router-dom';
import { AdminRoute, LoginRoute, ReportsRoute } from './auth/RouteGuard';

export default function App() {
  return <Routes>
    <Route path="/login" element={<LoginRoute />} />
    <Route path="/reports" element={<ReportsRoute />} />
    <Route path="/source" element={<AdminRoute />} />
    <Route path="/data-mart" element={<AdminRoute />} />
    <Route path="/etl" element={<AdminRoute />} />
    <Route path="/quality" element={<AdminRoute />} />
    <Route path="/logs" element={<AdminRoute />} />
    <Route path="/settings" element={<AdminRoute />} />
    <Route path="/" element={<AdminRoute />} />
    <Route path="*" element={<AdminRoute />} />
  </Routes>;
}
