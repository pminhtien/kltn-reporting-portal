import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { ColumnsType, TablePaginationConfig } from 'antd/es/table';
import {
  readEtlRun,
  readEtlRuns,
  readEtlValidation,
} from '../services/etlApi';
import type {
  EtlRunStatus,
  EtlRunSummary,
  EtlRunValidationItem,
} from '../types/etl';

const statusLabels: Record<EtlRunStatus, string> = {
  PENDING: 'Đang chờ',
  RUNNING: 'Đang chạy',
  SUCCESS: 'Thành công',
  FAILED: 'Thất bại',
};

const statusColors: Record<EtlRunStatus, string> = {
  PENDING: 'default',
  RUNNING: 'blue',
  SUCCESS: 'green',
  FAILED: 'red',
};

export default function SystemLogsPage() {
  const [runs, setRuns] = useState<EtlRunSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<EtlRunStatus | undefined>();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<EtlRunSummary | null>(null);
  const [checks, setChecks] = useState<EtlRunValidationItem[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    readEtlRuns(page, pageSize, statusFilter, controller.signal)
      .then(data => {
        setRuns(data.items);
        setTotal(data.total);
      })
      .catch(cause => {
        if (!controller.signal.aborted) {
          setRuns([]);
          setError(cause instanceof Error ? cause.message : 'Không thể tải nhật ký ETL.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [page, pageSize, statusFilter]);

  useEffect(() => {
    if (selectedId === null) return;
    const controller = new AbortController();
    Promise.all([
      readEtlRun(selectedId, controller.signal),
      readEtlValidation(selectedId, controller.signal),
    ]).then(([run, validation]) => {
      setSelectedRun(run);
      setChecks(validation.items);
    }).catch(cause => {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : 'Không thể tải chi tiết phiên.');
      }
    });
    return () => controller.abort();
  }, [selectedId]);

  const columns = useMemo<ColumnsType<EtlRunSummary>>(() => [
    { title: 'Thời gian', dataIndex: 'created_at', render: value => value ? String(value) : '—' },
    { title: 'Người thực hiện', dataIndex: 'actor_id', width: 130 },
    { title: 'Tác vụ', dataIndex: 'run_type', render: value => ({
      ALL_DATA: 'Nạp toàn bộ dữ liệu',
      MONTH_RANGE: 'Nạp theo khoảng tháng',
      SINGLE_MONTH: 'Nạp lại một tháng',
    }[String(value)] ?? String(value)) },
    { title: 'Trạng thái', dataIndex: 'status', width: 130, render: value => <Tag color={statusColors[value as EtlRunStatus]}>{statusLabels[value as EtlRunStatus]}</Tag> },
    { title: 'Thời lượng', dataIndex: 'duration_ms', width: 120, render: value => value === null ? '—' : `${value} ms` },
    { title: 'Lỗi', dataIndex: 'error_message', ellipsis: true, render: value => value ?? '—' },
    { title: 'Chi tiết', width: 90, render: (_, row) => <Button size="small" onClick={() => setSelectedId(row.run_id)}>Xem</Button> },
  ], []);

  const pagination: TablePaginationConfig = {
    current: page,
    pageSize,
    total,
    showSizeChanger: true,
    pageSizeOptions: ['10', '20', '50', '100'],
    showTotal: count => `Tổng ${count} sự kiện`,
  };

  return <div className="overview">
    <div className="page-heading">
      <div>
        <Typography.Text className="eyebrow">QUẢN TRỊ DỮ LIỆU / NHẬT KÝ</Typography.Text>
        <Typography.Title level={2}>Nhật ký hệ thống</Typography.Title>
        <Typography.Text type="secondary">
          Nhật ký chỉ bao gồm các sự kiện ETL thực tế được lưu trong etl.etl_run.
        </Typography.Text>
      </div>
    </div>

    {error && <Alert type="error" showIcon message="Không thể tải nhật ký" description={error} />}

    <Card bordered={false} className="section-gap">
      <Space wrap>
        <Select
          allowClear
          style={{ width: 180 }}
          placeholder="Lọc trạng thái"
          value={statusFilter}
          options={[
            { value: 'PENDING', label: 'Đang chờ' },
            { value: 'RUNNING', label: 'Đang chạy' },
            { value: 'SUCCESS', label: 'Thành công' },
            { value: 'FAILED', label: 'Thất bại' },
          ]}
          onChange={value => {
            setStatusFilter(value);
            setPage(1);
          }}
        />
      </Space>
      <Table<EtlRunSummary>
        rowKey="run_id"
        columns={columns}
        dataSource={runs}
        loading={loading}
        pagination={pagination}
        onChange={next => {
          setPage(next.current ?? 1);
          setPageSize(next.pageSize ?? 20);
        }}
        scroll={{ x: 1100 }}
      />
    </Card>

    <Modal
      open={selectedId !== null}
      title="Chi tiết phiên ETL"
      onCancel={() => {
        setSelectedId(null);
        setSelectedRun(null);
        setChecks([]);
      }}
      footer={null}
      width={760}
    >
      {selectedRun && <>
        <Typography.Paragraph><strong>Mã phiên:</strong> {selectedRun.run_id}</Typography.Paragraph>
        <Typography.Paragraph><strong>Người thực hiện:</strong> {selectedRun.actor_id}</Typography.Paragraph>
        <Typography.Paragraph><strong>Kỳ:</strong> {selectedRun.first_month_end} → {selectedRun.last_month_end}</Typography.Paragraph>
        <Typography.Paragraph><strong>Trạng thái:</strong> {statusLabels[selectedRun.status]}</Typography.Paragraph>
        <Typography.Paragraph><strong>Chất lượng:</strong> {selectedRun.quality_status}</Typography.Paragraph>
        <Typography.Paragraph><strong>Lỗi:</strong> {selectedRun.error_message ?? 'Không có lỗi'}</Typography.Paragraph>
        {checks.map((check, index) => <Alert
          key={`${check.run_id}-${check.check_code}-${check.period_end}-${check.target_object}-${index}`}
          type={check.status === 'PASSED' ? 'success' : check.status === 'WARNING' ? 'warning' : 'error'}
          showIcon
          message={`${check.check_code}: ${check.message ?? ''}`}
          description={`${check.target_object} · Kỳ ${check.period_end}`}
          style={{ marginBottom: 8 }}
        />)}
      </>}
    </Modal>
  </div>;
}
