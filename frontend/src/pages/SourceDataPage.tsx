import { useEffect, useMemo, useState } from 'react';
import {
  Alert, Button, Card, Drawer, Empty, Form, Input, Select, Space,
  Table, Tabs, Tag, Typography,
} from 'antd';
import type { ColumnsType, TablePaginationConfig } from 'antd/es/table';
import type { Customer, CustomerType, SourceDataPage } from '../types/sourceData';
import {
  readCustomer,
  readCustomers,
  SourceDataApiError,
  type CustomerQuery,
} from '../services/sourceDataApi';

const CUSTOMER_TYPES: { value: CustomerType; label: string }[] = [
  { value: 'INDIVIDUAL', label: 'Cá nhân' },
  { value: 'CORPORATE', label: 'Doanh nghiệp' },
  { value: 'QTDND', label: 'QTDND' },
];

const TABS = [
  'Khách hàng',
  'Hợp đồng',
  'Giấy nhận nợ',
  'Lịch trả nợ',
  'Giao dịch',
  'TSBĐ',
  'Giám sát sau giải ngân',
  'Hoạt động QTDND',
];

interface CustomerFilters {
  search?: string;
  customer_type?: CustomerType;
  customer_status?: string;
}

function customerLabel(type: CustomerType): string {
  return CUSTOMER_TYPES.find(item => item.value === type)?.label ?? type;
}

function CustomerTab() {
  const [filters, setFilters] = useState<CustomerFilters>({});
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [data, setData] = useState<SourceDataPage<Customer> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<Customer | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    const query: CustomerQuery = {
      page,
      page_size: pageSize,
      ...filters,
    };
    readCustomers(query, controller.signal)
      .then(setData)
      .catch(cause => {
        if (controller.signal.aborted) return;
        setData(null);
        setError(cause instanceof SourceDataApiError
          ? cause.message
          : 'Không thể tải danh sách khách hàng.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters, page, pageSize]);

  useEffect(() => {
    if (selectedId === null) return;
    const controller = new AbortController();
    setDetail(null);
    setDetailError('');
    setDetailLoading(true);
    readCustomer(selectedId, controller.signal)
      .then(setDetail)
      .catch(cause => {
        if (controller.signal.aborted) return;
        setDetailError(cause instanceof SourceDataApiError
          ? cause.message
          : 'Không thể tải thông tin chi tiết.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setDetailLoading(false);
      });
    return () => controller.abort();
  }, [selectedId]);

  const columns = useMemo<ColumnsType<Customer>>(() => [
    {
      title: 'Mã',
      dataIndex: 'customer_code',
      width: 130,
      render: value => <Typography.Text strong>{String(value)}</Typography.Text>,
    },
    {
      title: 'Tên khách hàng',
      dataIndex: 'customer_name',
      ellipsis: true,
    },
    {
      title: 'Loại',
      dataIndex: 'customer_type',
      width: 140,
      render: (value: CustomerType) => <Tag>{customerLabel(value)}</Tag>,
    },
    {
      title: 'Trạng thái',
      dataIndex: 'customer_status',
      width: 130,
    },
    {
      title: 'Mã số thuế',
      dataIndex: 'tax_code',
      width: 150,
      render: value => value ?? '—',
    },
    {
      title: 'Ngày tạo',
      dataIndex: 'created_date',
      width: 120,
    },
  ], []);

  const pagination: TablePaginationConfig = {
    current: page,
    pageSize,
    total: data?.total ?? 0,
    showSizeChanger: true,
    pageSizeOptions: ['10', '20', '50', '100'],
    showTotal: total => `Tổng ${total} khách hàng`,
  };

  return <>
    <Card bordered={false} className="source-filter-card">
      <Form layout="inline" onFinish={(values: CustomerFilters) => {
        setFilters({
          search: values.search?.trim() || undefined,
          customer_type: values.customer_type,
          customer_status: values.customer_status?.trim() || undefined,
        });
        setPage(1);
      }}>
        <Form.Item name="search" label="Tìm kiếm">
          <Input allowClear placeholder="Mã, tên hoặc mã số thuế" maxLength={100} />
        </Form.Item>
        <Form.Item name="customer_type" label="Loại khách hàng">
          <Select allowClear style={{ width: 180 }} options={CUSTOMER_TYPES}
            placeholder="Tất cả" />
        </Form.Item>
        <Form.Item name="customer_status" label="Trạng thái">
          <Input allowClear placeholder="Trạng thái nguồn" maxLength={100} />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit">Tra cứu</Button>
        </Form.Item>
      </Form>
    </Card>

    {error && <Alert type="error" showIcon message="Không thể tải dữ liệu" description={error} />}

    <Table<Customer>
      rowKey="customer_id"
      columns={columns}
      dataSource={data?.items ?? []}
      loading={loading}
      pagination={pagination}
      locale={{ emptyText: loading ? 'Đang tải...' : <Empty description="Không có dữ liệu khách hàng" /> }}
      onChange={next => {
        setPage(next.current ?? 1);
        setPageSize(next.pageSize ?? 20);
      }}
      onRow={record => ({
        onClick: () => setSelectedId(record.customer_id),
      })}
      scroll={{ x: 900 }}
    />

    <Drawer
      title="Thông tin khách hàng"
      placement="right"
      width={520}
      open={selectedId !== null}
      onClose={() => setSelectedId(null)}
    >
      {detailLoading && <Typography.Text>Đang tải...</Typography.Text>}
      {detailError && <Alert type="error" showIcon message={detailError} />}
      {detail && <Space direction="vertical" size="middle" style={{ width: '100%' }}>
        <Typography.Title level={4}>{detail.customer_name}</Typography.Title>
        <Typography.Text><strong>Mã:</strong> {detail.customer_code}</Typography.Text>
        <Typography.Text><strong>Loại:</strong> {customerLabel(detail.customer_type)}</Typography.Text>
        <Typography.Text><strong>Trạng thái:</strong> {detail.customer_status}</Typography.Text>
        <Typography.Text><strong>Mã số thuế:</strong> {detail.tax_code ?? '—'}</Typography.Text>
        <Typography.Text><strong>Địa chỉ:</strong> {detail.address ?? '—'}</Typography.Text>
        <Typography.Text><strong>Điện thoại:</strong> {detail.phone_number ?? '—'}</Typography.Text>
        <Typography.Text><strong>Email:</strong> {detail.email ?? '—'}</Typography.Text>
        <Typography.Text><strong>Ngày tạo:</strong> {detail.created_date}</Typography.Text>
        <Typography.Text><strong>QTDND liên kết:</strong> {detail.affiliated_qtdnd_id ?? '—'}</Typography.Text>
        <Typography.Text><strong>Quan hệ liên kết:</strong> {detail.affiliation_type ?? '—'}</Typography.Text>
      </Space>}
    </Drawer>
  </>;
}

export default function SourceDataPage() {
  const items = TABS.map((label, index) => ({
    key: String(index),
    label,
    children: index === 0
      ? <CustomerTab />
      : <Card bordered={false}>
          <Empty description={`Tab ${label} chưa triển khai`} />
          <Typography.Text type="secondary">
            Chức năng này chưa có trong vertical slice hiện tại.
          </Typography.Text>
        </Card>,
  }));

  return <div className="source-page">
    <div className="page-heading">
      <div>
        <div className="eyebrow">DỮ LIỆU NGUỒN</div>
        <Typography.Title level={2}>Tra cứu dữ liệu nguồn</Typography.Title>
        <Typography.Text type="secondary">
          Dữ liệu đọc trực tiếp từ PostgreSQL kltn_sim.
        </Typography.Text>
      </div>
    </div>
    <Tabs items={items} />
  </div>;
}
