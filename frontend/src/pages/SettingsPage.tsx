import { useEffect, useState } from 'react';
import {
  Alert,
  Card,
  Descriptions,
  Statistic,
  Typography,
} from 'antd';
import { readHealth } from '../services/healthApi';
import { readEtlOverview } from '../services/etlApi';
import type { HealthSnapshot } from '../types/health';
import type { EtlOverview } from '../types/etl';

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthSnapshot | null>(null);
  const [etl, setEtl] = useState<EtlOverview | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      readHealth(controller.signal),
      readEtlOverview(controller.signal),
    ]).then(([healthData, etlData]) => {
      setHealth(healthData);
      setEtl(etlData);
    }).catch(cause => {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : 'Không thể tải cấu hình.');
      }
    });
    return () => controller.abort();
  }, []);

  return <div className="overview">
    <div className="page-heading">
      <div>
        <Typography.Text className="eyebrow">QUẢN TRỊ DỮ LIỆU / CẤU HÌNH</Typography.Text>
        <Typography.Title level={2}>Cấu hình</Typography.Title>
        <Typography.Text type="secondary">
          Thông tin trạng thái hệ thống, chỉ đọc; không hiển thị mật khẩu hoặc DSN.
        </Typography.Text>
      </div>
    </div>

    {error && <Alert type="error" showIcon message="Không thể tải cấu hình" description={error} />}

    <Card title="Kết nối và database" bordered={false} className="section-gap">
      <Descriptions column={{ xs: 1, sm: 2 }} bordered size="small">
        <Descriptions.Item label="Liveness">{health?.live === 'alive' ? 'Đang hoạt động' : 'Không xác định'}</Descriptions.Item>
        <Descriptions.Item label="Readiness">{health?.ready?.status === 'ready' ? 'Sẵn sàng' : 'Chưa sẵn sàng'}</Descriptions.Item>
        <Descriptions.Item label="Database">{health?.ready?.database.name ?? etl?.database.name ?? 'Không xác định'}</Descriptions.Item>
        <Descriptions.Item label="Chế độ truy cập">{health?.ready?.database.read_only === true ? 'Chỉ đọc' : 'Chưa xác minh'}</Descriptions.Item>
        <Descriptions.Item label="Chế độ báo cáo">Chỉ đọc</Descriptions.Item>
        <Descriptions.Item label="Kết nối">{health?.ready?.database.connected === true ? 'Đã kết nối' : 'Chưa xác minh'}</Descriptions.Item>
      </Descriptions>
    </Card>

    <Card title="Dữ liệu và ETL" bordered={false} className="section-gap">
      <Descriptions column={{ xs: 1, sm: 2 }} bordered size="small">
        <Descriptions.Item label="Phạm vi dữ liệu">{etl?.data_from_month && etl.data_to_month
          ? `${etl.data_from_month} → ${etl.data_to_month}` : 'Chưa xác định'}</Descriptions.Item>
        <Descriptions.Item label="Kỳ Data Mart gần nhất">{etl?.latest_period ?? 'Chưa có'}</Descriptions.Item>
        <Descriptions.Item label="Stored Procedure">{etl?.procedure_count ?? 0}</Descriptions.Item>
        <Descriptions.Item label="Phiên ETL gần nhất">{etl?.latest_run?.run_id ?? 'Chưa có'}</Descriptions.Item>
        <Descriptions.Item label="Trạng thái ETL">{etl?.latest_run?.status ?? 'Chưa có'}</Descriptions.Item>
        <Descriptions.Item label="Chất lượng">{etl?.latest_run?.quality_status ?? 'Chưa có'}</Descriptions.Item>
      </Descriptions>
    </Card>

    <Card bordered={false} className="section-gap">
      <Statistic title="Chế độ hệ thống" value="Chỉ đọc" />
      <Typography.Text type="secondary">
        Không thực hiện ETL hoặc ghi database từ trang cấu hình.
      </Typography.Text>
    </Card>
  </div>;
}
