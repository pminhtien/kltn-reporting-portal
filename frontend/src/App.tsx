import { Route, Routes } from 'react-router-dom';
import MainLayout from './layouts/MainLayout';
import { navigation } from './layouts/navigation';
import OverviewPage from './pages/OverviewPage';
import PlaceholderPage from './pages/PlaceholderPage';

export default function App() {
  return <Routes>
    <Route element={<MainLayout />}>
      <Route index element={<OverviewPage />} />
      {navigation.slice(1).map(item => <Route key={item.path} path={item.path} element={<PlaceholderPage title={item.label} />} />)}
      <Route path="*" element={<PlaceholderPage title="Không tìm thấy trang" />} />
    </Route>
  </Routes>;
}
