import { Button, Card, Result, Tag, Typography } from 'antd';
import { ToolOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

export default function PlaceholderPage({ title }: { title: string }) {
  const navigate = useNavigate();
  return <>
    <Typography.Title level={2}>{title}</Typography.Title>
    <Card bordered={false}>
      <Result icon={<ToolOutlined style={{ color: '#718096' }} />}
        title="Chưa triển khai"
        subTitle="Phân hệ này chỉ có khung điều hướng trong giai đoạn 1. Không có chức năng nghiệp vụ hoạt động."
        extra={<><Tag>Giai đoạn sau</Tag><Button onClick={() => navigate('/')}>Về Tổng quan</Button></>} />
    </Card>
  </>;
}
