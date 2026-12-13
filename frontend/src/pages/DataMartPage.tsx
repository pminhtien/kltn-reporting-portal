import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Form,
  Input,
  Row,
  Select,
  Statistic,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { ColumnsType, TablePaginationConfig } from 'antd/es/table';
import { type Dayjs } from 'dayjs';
import { readDataMartOverview, readDataMartRows } from '../services/dataMartApi';
import type {
  DataMartOverview,
  DataMartRows,
  DataMartTableName,
} from '../types/dataMart';

interface QueryValues {
  search?: string;
  period?: Dayjs;
  filter_column?: string;
  filter_value?: string;
}

const grainColumns: Record<DataMartTableName, string[]> = {
  dim_date: ['date_sk'],
  dim_customer: ['customer_sk'],
  dim_branch: ['branch_sk'],
  dim_loan_contract: ['contract_sk'],
  dim_loan_disbursement: ['disbursement_sk'],
  dim_loan_product: ['product_sk'],
  dim_debt_group: ['debt_group_sk'],
  fact_contract_monthly: ['date_sk', 'contract_sk'],
  fact_disbursement_monthly: ['date_sk', 'disbursement_sk'],
  fact_qtdnd_monthly: ['date_sk', 'customer_sk'],
};

export default function DataMartPage() {
  const [form] = Form.useForm<QueryValues>();
  const [overview, setOverview] = useState<DataMartOverview | null>(null);
  const [tableName, setTableName] = useState<DataMartTableName>('dim_customer');
  const [rows, setRows] = useState<DataMartRows | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [filters, setFilters] = useState<QueryValues>({});

  useEffect(() => {
    readDataMartOverview()
      .then(setOverview)
      .catch(cause => setError(cause instanceof Error ? cause.message : 'Không thể tải Data Mart.'));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    readDataMartRows(tableName, {
      page,
      page_size: pageSize,
      search: filters.search,
      period: filters.period?.endOf('month').format('YYYY-MM-DD'),
      filter_column: filters.filter_column,
      filter_value: filters.filter_value,
    }, controller.signal).then(setRows).catch(cause => {
      if (!controller.signal.aborted) {
        setRows(null);
        setError(cause instanceof Error ? cause.message : 'Không thể tải dữ liệu bảng.');
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [tableName, page, pageSize, filters]);

  const selected = overview?.tables.find(table => table.name === tableName);
  const columns = useMemo<ColumnsType<Record<string, string | number | boolean | null>>>(() =>
    (rows?.columns ?? []).map(column => ({
      title: column,
      dataIndex: column,
      ellipsis: true,
      width: 160,
      render: value => value === null || value === undefined ? '—' : String(value),
    })),
  [rows?.columns]);

  const pagination: TablePaginationConfig = {
    current: page,
    pageSize,
    total: rows?.total ?? 0,
    showSizeChanger: true,
    pageSizeOptions: ['10', '20', '50', '100'],
    showTotal: total => `Tổng ${total} dòng`,
  };

  return <div className="overview">
    <div className="page-heading">
      <div>
        <Typography.Text className="eyebrow">QUẢN TRỊ DỮ LIỆU / DATA MART</Typography.Text>
        <Typography.Title level={2}>Data Mart</Typography.Title>
        <Typography.Text type="secondary">
          7 Dimension và 3 Fact phục vụ báo cáo quản trị.
        </Typography.Text>
      </div>
    </div>

    {error && <Alert type="error" showIcon message="Không thể tải Data Mart" description={error} />}

    <Row gutter={[16, 16]}>
      <Col xs={24} sm={8}>
        <Card><Statistic title="Dimension" value={overview?.tables.filter(t => t.kind === 'DIMENSION').length ?? 0} /></Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card><Statistic title="Fact" value={overview?.tables.filter(t => t.kind === 'FACT').length ?? 0} /></Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card><Statistic title="Dòng dữ liệu" value={overview?.tables.reduce((sum, table) => sum + table.row_count, 0) ?? 0} /></Card>
      </Col>
    </Row>

    <Card title="Danh sách bảng" bordered={false} className="section-gap">
      <Table<DataMartOverview['tables'][number]>
        rowKey="name"
        loading={overview === null && error === ''}
        dataSource={overview?.tables ?? []}
        pagination={false}
        columns={[
          { title: 'Bảng', dataIndex: 'label', render: (_, row) => <><Typography.Text strong>{row.label}</Typography.Text><br/><Typography.Text type="secondary">{row.name}</Typography.Text></> },
          { title: 'Loại', dataIndex: 'kind', render: value => <Tag color={value === 'FACT' ? 'blue' : 'green'}>{value === 'FACT' ? 'Fact' : 'Dimension'}</Tag> },
          { title: 'Số dòng', dataIndex: 'row_count' },
          { title: 'Grain', dataIndex: 'grain' },
          { title: 'Kỳ dữ liệu', render: (_, row) => row.data_from && row.data_to ? `${row.data_from} → ${row.data_to}` : '—' },
          { title: 'Thời điểm nạp', dataIndex: 'loaded_at', render: value => value ? String(value) : '—' },
          { title: 'Xem', render: (_, row) => <Typography.Link onClick={() => {
            setTableName(row.name);
            setPage(1);
            setFilters({});
          }}>Xem dữ liệu</Typography.Link> },
        ]}
        scroll={{ x: 1000 }}
      />
    </Card>

    <Card title={`Dữ liệu: ${selected?.label ?? tableName}`} bordered={false} className="section-gap">
      <Typography.Paragraph type="secondary">{selected?.description}</Typography.Paragraph>
      <Select
        value={tableName}
        style={{ width: 260, marginBottom: 16 }}
        options={(overview?.tables ?? []).map(table => ({
          value: table.name,
          label: table.label,
        }))}
        onChange={value => {
          setTableName(value);
          setPage(1);
          setFilters({});
        }}
      />
      <Form<QueryValues>
        form={form}
        layout="inline"
        onFinish={values => {
          setFilters({
            search: values.search?.trim() || undefined,
            period: values.period,
            filter_column: values.filter_column,
            filter_value: values.filter_value?.trim() || undefined,
          });
          setPage(1);
        }}
      >
        <Form.Item name="search" label="Tìm kiếm">
          <Input allowClear placeholder="Nội dung văn bản" maxLength={100} />
        </Form.Item>
        {selected?.kind === 'FACT' && <Form.Item name="period" label="Kỳ">
          <DatePicker picker="month" format="MM/YYYY" />
        </Form.Item>}
        <Form.Item name="filter_column" label="Cột lọc">
          <Select
            allowClear
            style={{ width: 180 }}
            placeholder="Chọn cột"
            options={(selected?.columns ?? []).map(column => ({ value: column, label: column }))}
          />
        </Form.Item>
        <Form.Item name="filter_value" label="Giá trị">
          <Input allowClear placeholder="Giá trị chính xác" maxLength={100} />
        </Form.Item>
        <Form.Item><Button type="primary" htmlType="submit">Tra cứu</Button></Form.Item>
        <Form.Item><Button onClick={() => {
          form.resetFields();
          setFilters({});
          setPage(1);
        }}>Đặt lại</Button></Form.Item>
      </Form>
      <Table<Record<string, string | number | boolean | null>>
        rowKey={record => grainColumns[tableName]
          .map(column => String(record[column] ?? ''))
          .join(':')}
        columns={columns}
        dataSource={rows?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={next => {
          setPage(next.current ?? 1);
          setPageSize(next.pageSize ?? 20);
        }}
        scroll={{ x: Math.max(900, columns.length * 160) }}
      />
    </Card>
  </div>;
}
