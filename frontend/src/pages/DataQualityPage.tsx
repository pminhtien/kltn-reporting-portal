import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Form,
  Row,
  Select,
  Statistic,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { ColumnsType, TablePaginationConfig } from 'antd/es/table';
import type { Dayjs } from 'dayjs';
import {
  readDataQualityOverview,
  readDataQualityResults,
} from '../services/dataQualityApi';
import type {
  DataQualityItem,
  DataQualityOverview,
  DataQualityStatus,
} from '../types/dataQuality';

interface FilterValues {
  period_end?: Dayjs;
  table_name?: string;
  rule?: string;
  status?: DataQualityStatus;
}

const statusLabels: Record<DataQualityStatus, string> = {
  PASSED: 'Đạt',
  WARNING: 'Cần lưu ý',
  FAILED: 'Không đạt',
};

const statusColors: Record<DataQualityStatus, string> = {
  PASSED: 'green',
  WARNING: 'orange',
  FAILED: 'red',
};

export default function DataQualityPage() {
  const [form] = Form.useForm<FilterValues>();
  const [overview, setOverview] = useState<DataQualityOverview | null>(null);
  const [items, setItems] = useState<DataQualityItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [filters, setFilters] = useState<FilterValues>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    readDataQualityOverview()
      .then(setOverview)
      .catch(cause => setError(cause instanceof Error ? cause.message : 'Không thể tải tổng quan.'));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    readDataQualityResults({
      page,
      page_size: pageSize,
      period_end: filters.period_end?.endOf('month').format('YYYY-MM-DD'),
      table_name: filters.table_name,
      rule: filters.rule,
      status: filters.status,
    }, controller.signal).then(data => {
      setItems(data.items);
      setTotal(data.total);
    }).catch(cause => {
      if (!controller.signal.aborted) {
        setItems([]);
        setError(cause instanceof Error ? cause.message : 'Không thể tải kết quả.');
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [page, pageSize, filters]);

  const columns = useMemo<ColumnsType<DataQualityItem>>(() => [
    {
      title: 'Phiên',
      dataIndex: 'run_id',
      width: 150,
      render: value => <>
        <Typography.Text code>{String(value).slice(0, 8)}</Typography.Text>
        {overview?.latest_run_id === value && <Tag color="blue">Phiên mới nhất</Tag>}
      </>,
    },
    { title: 'Kỳ', dataIndex: 'period_end', width: 110 },
    { title: 'Bảng', dataIndex: 'target_object', ellipsis: true },
    { title: 'Quy tắc', dataIndex: 'check_code', width: 180 },
    { title: 'Trạng thái', dataIndex: 'status', width: 120, render: value => <Tag color={statusColors[value as DataQualityStatus]}>{statusLabels[value as DataQualityStatus]}</Tag> },
    { title: 'Kỳ vọng', dataIndex: 'expected_value', width: 100, render: value => value ?? '—' },
    { title: 'Thực tế', dataIndex: 'actual_value', width: 100, render: value => value ?? '—' },
    { title: 'Sai lệch', dataIndex: 'deviation', width: 100, render: value => value ?? '—' },
    { title: 'Thông báo', dataIndex: 'message', ellipsis: true },
    { title: 'Kiểm tra lúc', dataIndex: 'checked_at', width: 170, render: value => String(value) },
  ], [overview?.latest_run_id]);

  const pagination: TablePaginationConfig = {
    current: page,
    pageSize,
    total,
    showSizeChanger: true,
    pageSizeOptions: ['10', '20', '50', '100'],
    showTotal: count => `Tổng ${count} kết quả`,
  };

  return <div className="overview">
    <div className="page-heading">
      <div>
        <Typography.Text className="eyebrow">QUẢN TRỊ DỮ LIỆU / KIỂM THỬ</Typography.Text>
        <Typography.Title level={2}>Kiểm thử dữ liệu</Typography.Title>
        <Typography.Text type="secondary">
          Kết quả kiểm tra chất lượng được tạo bởi ETL và lưu trong lịch sử.
        </Typography.Text>
      </div>
    </div>

    {error && <Alert type="error" showIcon message="Không thể tải dữ liệu kiểm thử" description={error} />}

    <Row gutter={[16, 16]}>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Tổng kết quả" value={overview?.total ?? 0} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Đạt" value={overview?.passed ?? 0} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Cần lưu ý" value={overview?.warning ?? 0} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Không đạt" value={overview?.failed ?? 0} /></Card></Col>
    </Row>

    <Card title="Tra cứu kết quả" bordered={false} className="section-gap">
      <Form<FilterValues>
        form={form}
        layout="inline"
        onFinish={values => {
          setFilters(values);
          setPage(1);
        }}
      >
        <Form.Item name="period_end" label="Kỳ">
          <DatePicker picker="month" format="MM/YYYY" />
        </Form.Item>
        <Form.Item name="table_name" label="Bảng">
          <Select
            allowClear
            style={{ width: 220 }}
            options={(overview?.tables ?? []).map(table => ({ value: table, label: table }))}
          />
        </Form.Item>
        <Form.Item name="rule" label="Quy tắc">
          <Select
            allowClear
            style={{ width: 220 }}
            options={(overview?.rules ?? []).map(rule => ({ value: rule, label: rule }))}
          />
        </Form.Item>
        <Form.Item name="status" label="Trạng thái">
          <Select allowClear style={{ width: 150 }} options={[
            { value: 'PASSED', label: 'Đạt' },
            { value: 'WARNING', label: 'Cần lưu ý' },
            { value: 'FAILED', label: 'Không đạt' },
          ]} />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit">Tra cứu</Button>
        </Form.Item>
        <Form.Item>
          <Button onClick={() => {
            form.resetFields();
            setFilters({});
            setPage(1);
          }}>Đặt lại</Button>
        </Form.Item>
      </Form>
      <Table<DataQualityItem>
        rowKey={(record, index) => `${record.run_id}-${record.check_code}-${record.period_end}-${record.target_object}-${index}`}
        columns={columns}
        dataSource={items}
        loading={loading}
        pagination={pagination}
        onChange={next => {
          setPage(next.current ?? 1);
          setPageSize(next.pageSize ?? 20);
        }}
        scroll={{ x: 1200 }}
      />
    </Card>
  </div>;
}
