import {
  AppstoreOutlined, DatabaseOutlined, DashboardOutlined, ApartmentOutlined,
  ExperimentOutlined, BarChartOutlined, FileTextOutlined, SettingOutlined,
} from '@ant-design/icons';

export const navigation = [
  { path: '/', label: 'Tổng quan', icon: <DashboardOutlined /> },
  { path: '/source', label: 'Dữ liệu nguồn', icon: <DatabaseOutlined /> },
  { path: '/data-mart', label: 'Data Mart', icon: <AppstoreOutlined /> },
  { path: '/etl', label: 'Quản lý ETL', icon: <ApartmentOutlined /> },
  { path: '/quality', label: 'Kiểm thử dữ liệu', icon: <ExperimentOutlined /> },
  { path: '/reports', label: 'Báo cáo quản trị', icon: <BarChartOutlined /> },
  { path: '/logs', label: 'Nhật ký hệ thống', icon: <FileTextOutlined /> },
  { path: '/settings', label: 'Cấu hình', icon: <SettingOutlined /> },
];
