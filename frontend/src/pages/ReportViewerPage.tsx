import { useState } from 'react';
import { Button, Card, Empty, Layout, Menu, Space, Tooltip, Typography } from 'antd';
import {
  DashboardOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  TableOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { clearSession, type ReportSession } from '../auth/session';
import LocalDashboardPage from './LocalDashboardPage';
import ReportTablePage from './ReportTablePage';

const embedUrl = (import.meta.env.VITE_POWERBI_EMBED_URL ?? '').trim();
const { Sider, Content } = Layout;
const externalLinks = [
  {
    label: 'Power BI Service',
    url: (import.meta.env.VITE_POWERBI_SERVICE_URL ?? '').trim(),
  },
  {
    label: 'Tệp PBIX',
    url: (import.meta.env.VITE_POWERBI_PBIX_URL ?? '').trim(),
  },
  {
    label: 'PDF',
    url: (import.meta.env.VITE_POWERBI_PDF_URL ?? '').trim(),
  },
  {
    label: 'PowerPoint',
    url: (import.meta.env.VITE_POWERBI_PPT_URL ?? '').trim(),
  },
].filter(item => item.url);

function EmbedReport() {
  if (!embedUrl) {
    return <Card variant="borderless">
      <Empty description="Chưa cấu hình URL báo cáo nhúng" />
    </Card>;
  }
  return <iframe
    className="powerbi-frame"
    title="Báo cáo Power BI"
    src={embedUrl}
    allow="fullscreen"
    referrerPolicy="strict-origin-when-cross-origin"
  />;
}

function ExternalReport() {
  if (!externalLinks.length) {
    return <Card variant="borderless">
      <Empty description="Chưa cấu hình liên kết hoặc tệp báo cáo" />
    </Card>;
  }
  return <div className="external-report-grid">
    {externalLinks.map(item => <Card variant="borderless" key={item.label}>
      <Typography.Title level={4}>{item.label}</Typography.Title>
      <Button type="primary" href={item.url} target="_blank" rel="noreferrer">
        Mở tài nguyên
      </Button>
    </Card>)}
  </div>;
}

export default function ReportViewerPage({ session }: { session: ReportSession }) {
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [activeMenu, setActiveMenu] = useState('dashboard');
  const logout = () => {
    clearSession();
    navigate('/login', { replace: true });
  };

  const menuItems = [
    {
      key: 'dashboard',
      label: 'Dashboard',
      icon: collapsed
        ? <Tooltip title="Dashboard" placement="right"><DashboardOutlined /></Tooltip>
        : <DashboardOutlined />,
    },
    {
      key: 'table',
      label: 'Báo cáo dạng bảng',
      icon: collapsed
        ? <Tooltip title="Báo cáo dạng bảng" placement="right"><TableOutlined /></Tooltip>
        : <TableOutlined />,
    },
  ];

  return <Layout className="report-app">
    <Sider
      width={220}
      collapsedWidth={64}
      collapsible
      collapsed={collapsed}
      onBreakpoint={setCollapsed}
      breakpoint="lg"
      trigger={null}
      theme="dark"
      className="report-sider"
    >
      <div className={`report-sider-toggle${collapsed ? ' report-sider-toggle-collapsed' : ''}`}>
        <Button
          type="text"
          aria-label={collapsed ? 'Mở sidebar' : 'Thu gọn sidebar'}
          icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          onClick={() => setCollapsed(value => !value)}
        />
      </div>
      <Menu
        mode="inline"
        theme="dark"
        inlineCollapsed={collapsed}
        selectedKeys={[activeMenu]}
        items={menuItems}
        onClick={({ key }) => setActiveMenu(key)}
      />
    </Sider>
    <Layout className="report-main-layout">
      <header className="report-header">
        <div>
          <Typography.Title level={4}>HỆ THỐNG BÁO CÁO QUẢN TRỊ</Typography.Title>
          <Typography.Text type="secondary">
            Kiểm soát hoạt động tín dụng sau giải ngân
          </Typography.Text>
        </div>
        <Space size="middle" wrap>
          <div className="report-user">
            <strong>{session.userName}</strong>
            <Typography.Text type="secondary">Người xem báo cáo</Typography.Text>
          </div>
          <Button icon={<LogoutOutlined />} onClick={logout}>Đăng xuất</Button>
        </Space>
      </header>
      <Content className="report-content">
        <div className="report-tab-panel" hidden={activeMenu !== 'dashboard'}>
          {session.method === 'EMBED' && <EmbedReport />}
          {session.method === 'EXTERNAL' && <ExternalReport />}
          {session.method === 'LOCAL' && <LocalDashboardPage />}
        </div>
        <div className="report-tab-panel" hidden={activeMenu !== 'table'}>
          <ReportTablePage />
        </div>
      </Content>
    </Layout>
  </Layout>;
}
