import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { Alert, Button, Card, Col, Empty, Row, Space, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ReloadOutlined, ApiOutlined, DatabaseOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { readHealth } from '../services/healthApi';
import type { HealthSnapshot, SchemaHealth } from '../types/health';

const { Title, Text, Paragraph } = Typography;
const errors: Record<string, string> = {
  DB_NOT_CONFIGURED: 'Chưa cấu hình tài khoản PostgreSQL trong backend/.env.',
  DB_DRIVER_UNAVAILABLE: 'Thiếu trình điều khiển PostgreSQL. Kiểm tra thư viện backend.',
  DB_CONNECTION_FAILED: 'Không thể thiết lập kết nối PostgreSQL. Kiểm tra dịch vụ và cấu hình cục bộ.',
  DB_CHECK_FAILED: 'Không hoàn tất kiểm tra metadata. Kiểm tra quyền đọc hoặc timeout.',
  WRONG_DATABASE: 'Đã kết nối nhưng không đúng cơ sở dữ liệu kltn_sim.',
  READ_ONLY_REQUIRED: 'Phiên kết nối không ở chế độ chỉ đọc. Đã dừng kiểm tra.',
  REQUIRED_OBJECTS_MISSING: 'Một số schema hoặc đối tượng bắt buộc không nhìn thấy qua tài khoản hiện tại.',
};

const columns: ColumnsType<SchemaHealth> = [
  { title: 'Schema', dataIndex: 'name', render: value => <Text code>{value}</Text> },
  { title: 'Trạng thái', dataIndex: 'exists', render: value => <Tag color={value ? 'green' : 'red'}>{value ? 'Nhìn thấy' : 'Không nhìn thấy'}</Tag> },
  { title: 'Bảng', dataIndex: 'table_count', align: 'right' },
  { title: 'Procedure', dataIndex: 'procedure_count', align: 'right' },
  { title: 'Đối tượng bắt buộc thiếu', dataIndex: 'missing_objects', render: (values: string[]) => values.length ? <Text type="danger">{values.length} đối tượng</Text> : 'Không' },
];

function StateCard({ title, icon, label, color, detail }: {
  title: string; icon: ReactNode; label: string; color: string; detail: string;
}) {
  return <Card className="status-card" bordered={false}>
    <Space size="small"><span className="metric-icon">{icon}</span><Text type="secondary">{title}</Text></Space>
    <div className="metric-value"><Tag color={color}>{label}</Tag></div>
    <Text type="secondary" className="metric-detail">{detail}</Text>
  </Card>;
}

export default function OverviewPage() {
  const [snapshot, setSnapshot] = useState<HealthSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const active = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setLoading(true);
    setSnapshot(null); // Không hiển thị dữ liệu lần trước như trạng thái hiện tại.
    const result = await readHealth(controller.signal);
    if (!controller.signal.aborted && active.current === controller) {
      setSnapshot(result);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    return () => active.current?.abort();
  }, [refresh]);

  const ready = snapshot?.ready;
  const connected = ready?.database.connected;
  const readOnly = ready?.database.read_only;
  const waiting = loading ? 'Đang kiểm tra' : 'Chưa xác định';
  const liveLabel = snapshot?.live === 'alive' ? 'Hoạt động' : snapshot?.live === 'unreachable' ? 'Không truy cập được' : waiting;
  const dbLabel = connected === true ? 'Đã kết nối' : connected === false ? 'Không kết nối' : waiting;
  const readyLabel = ready?.status === 'ready' ? 'Sẵn sàng' : ready?.status === 'not_ready' ? 'Chưa sẵn sàng' : waiting;
  const errorMessage = snapshot?.requestError === 'LIVE_UNAVAILABLE'
    ? 'Không xác minh được Backend API. Trạng thái PostgreSQL chưa xác định.'
    : snapshot?.requestError === 'READY_UNAVAILABLE'
      ? 'Backend phản hồi liveness nhưng chưa xác minh được readiness hoặc trạng thái PostgreSQL.'
      : ready?.error_code ? (errors[ready.error_code] ?? 'Không hoàn tất kiểm tra hệ thống.') : null;
  const checkedAt = snapshot ? new Date(snapshot.checkedAt).toLocaleString('vi-VN') : '—';

  return (
    <div className="overview">
      <div className="page-heading">
        <div>
          <Text className="eyebrow">VẬN HÀNH KỸ THUẬT / GIAI ĐOẠN 1</Text>
          <Title level={2}>Tổng quan hệ thống</Title>
          <Paragraph type="secondary">Kiểm tra API và khả năng đọc metadata từ PostgreSQL.</Paragraph>
        </div>
        <Button type="primary" icon={<ReloadOutlined />} loading={loading} onClick={() => void refresh()}>Kiểm tra lại</Button>
      </div>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}><StateCard title="Backend API" icon={<ApiOutlined />}
          label={liveLabel} color={snapshot?.live === 'alive' ? 'green' : snapshot?.live === 'unreachable' ? 'red' : 'default'}
          detail="Liveness · không phụ thuộc CSDL" /></Col>
        <Col xs={24} md={8}><StateCard title="PostgreSQL" icon={<DatabaseOutlined />}
          label={dbLabel} color={connected === true ? 'green' : connected === false ? 'red' : 'default'}
          detail={ready?.database.name ? `Database: ${ready.database.name}` : 'Chưa xác minh tên database'} /></Col>
        <Col xs={24} md={8}><StateCard title="Mức độ sẵn sàng" icon={<SafetyCertificateOutlined />}
          label={readyLabel} color={ready?.status === 'ready' ? 'green' : ready?.status === 'not_ready' ? 'red' : 'default'}
          detail="Readiness · kết nối, chỉ đọc, đối tượng bắt buộc" /></Col>
      </Row>
      {errorMessage && <Alert type="warning" showIcon message={errorMessage} className="section-gap" />}
      <Card bordered={false} className="section-gap" title="Cấu trúc cơ sở dữ liệu"
        extra={<Tag color={readOnly === true ? 'green' : readOnly === false ? 'red' : 'default'}>{readOnly === true ? 'Đã xác minh phiên chỉ đọc' : readOnly === false ? 'Không ở chế độ chỉ đọc' : 'Chưa xác minh chế độ chỉ đọc'}</Tag>}>
        <Paragraph type="secondary">Số bảng và procedure từ metadata nhìn thấy qua tài khoản kết nối, không phải số liệu giả lập.</Paragraph>
        <Table<SchemaHealth> columns={columns} dataSource={ready?.schemas ?? []} rowKey="name"
          pagination={false} loading={loading} size="middle" scroll={{ x: 650 }}
          locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={loading ? 'Đang truy vấn...' : 'Chưa có metadata xác minh'} /> }}
          expandable={{ rowExpandable: row => row.missing_objects.length > 0,
            expandedRowRender: row => <Text>{row.missing_objects.join(', ')}</Text> }} />
        <div className="check-footer"><Text type="secondary">Lần kiểm tra gần nhất: {checkedAt}</Text></div>
      </Card>
      <Alert className="section-gap" type="info" showIcon message="Giới hạn giai đoạn 1"
        description="Chỉ kiểm tra trạng thái và metadata. Không chạy ETL, không sửa dữ liệu, không xác nhận tính đúng đắn của KPI. Chưa có xác thực người dùng; chỉ chạy cục bộ." />
    </div>
  );
}
