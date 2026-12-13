import { useState } from 'react';
import { BankOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, Select, Typography } from 'antd';
import { useNavigate } from 'react-router-dom';
import { createSession, DEMO_USERS, saveSession, type DemoUserId } from '../auth/session';

export default function LoginPage() {
  const navigate = useNavigate();
  const [selectedUser, setSelectedUser] = useState<DemoUserId>('USER_1');

  const submit = () => {
    saveSession(createSession(selectedUser));
    navigate(selectedUser === 'USER_4' ? '/' : '/reports', { replace: true });
  };

  return <main className="login-page">
    <section className="login-brand">
      <div className="login-brand-icon"><BankOutlined /></div>
      <Typography.Title level={1}>HỆ THỐNG BÁO CÁO QUẢN TRỊ</Typography.Title>
      <Typography.Text>Kiểm soát hoạt động tín dụng sau giải ngân.</Typography.Text>
    </section>
    <Card className="login-card" variant="borderless">
      <Typography.Title level={3}>Đăng nhập</Typography.Title>
      <Form layout="vertical" onFinish={submit}>
        <Form.Item label="Tài khoản" required>
          <Select
            value={selectedUser}
            onChange={setSelectedUser}
            options={DEMO_USERS.map(user => ({ value: user.id, label: user.name }))}
          />
        </Form.Item>
        <Form.Item label="Mật khẩu">
          <Input.Password
            placeholder="Nhập mật khẩu"
            autoComplete="current-password"
          />
        </Form.Item>
        <Button type="primary" htmlType="submit" block size="large">
          Đăng nhập
        </Button>
      </Form>
    </Card>
  </main>;
}
