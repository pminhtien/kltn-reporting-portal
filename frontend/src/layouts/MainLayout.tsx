import { useState } from 'react';
import { Layout, Menu, Tag, Typography, Button } from 'antd';
import { BankOutlined, LockOutlined, MenuFoldOutlined, MenuUnfoldOutlined } from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { navigation } from './navigation';
import { clearSession, readSession } from '../auth/session';

const { Sider, Header, Content } = Layout;

export default function MainLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const session = readSession();
  const active = navigation.find(item => item.path === location.pathname);

  const logout = () => {
    clearSession();
    navigate('/login', { replace: true });
  };

  return (
    <Layout className="app-shell">
      <Sider width={250} collapsible collapsed={collapsed} collapsedWidth={64}
        breakpoint="lg" onBreakpoint={setCollapsed} trigger={null} theme="dark" className="app-sider">
        <div className="brand">
          <div className="brand-icon"><BankOutlined /></div>
          {!collapsed && <div><strong>Phần mềm báo cáo</strong><small>Kiểm soát tín dụng</small></div>}
        </div>
        {!collapsed && <p className="menu-caption">PHÂN HỆ</p>}
        <Menu mode="inline" theme="dark" selectedKeys={active ? [active.path] : []}
          items={navigation.map(({ path, label, icon }) => ({ key: path, label, icon }))}
          onClick={({ key }) => navigate(key)} />
        {!collapsed && <div className="sider-footer">Giai đoạn 1 · Môi trường phát triển</div>}
      </Sider>
      <Layout className="workspace">
        <Header className="app-header">
          <div className="header-left">
            <Button type="text" aria-label={collapsed ? 'Mở menu' : 'Thu gọn menu'}
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed(value => !value)} />
            <Typography.Text strong>{active?.label ?? 'Trang không tồn tại'}</Typography.Text>
          </div>
          <Tag icon={<LockOutlined />} color="blue">{session?.userName}</Tag>
          <Button onClick={logout}>Đăng xuất</Button>
        </Header>
        <Content className="main-content"><Outlet /></Content>
      </Layout>
    </Layout>
  );
}
