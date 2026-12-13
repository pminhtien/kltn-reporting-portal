import { useEffect, useMemo, useState } from 'react';
import dayjs, { type Dayjs } from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Empty, Form, Input, Select,
  Space, Table, Typography,
} from 'antd';
import { DownloadOutlined, RedoOutlined, SearchOutlined } from '@ant-design/icons';
import type { ColumnsType, TablePaginationConfig, TableProps } from 'antd/es/table';
import type {
  BC04FilterOptions, BC04Item, BC04Query, BC04Response,
  BC04SortBy,
} from '../../types/reporting';
import {
  readBC04FilterOptions, readBC04Page, ReportingApiError,
} from '../../services/reportingApi';
import { downloadReportExcel } from '../../services/reportingExport';
import {
  fixedColumn, formatCustomerType, formatDate, formatDecimal,
  formatMonth, formatPercent, PrintReportButton, ReportTermNote,
  type PrintSection,
} from './reportingUi';

const SORT_FIELDS: Record<string, BC04SortBy> = {
  customer_code: 'customer_code', customer_name: 'customer_name',
  contract_no: 'contract_no', branch_name: 'branch_name',
  product_name: 'product_name',
  ending_principal_balance: 'ending_principal_balance',
  allocated_collateral_value: 'allocated_collateral_value',
  coverage_ratio: 'coverage_ratio',
  monthly_monitoring_count: 'monthly_monitoring_count',
  last_monitoring_date: 'last_monitoring_date',
  days_since_last_monitoring: 'days_since_last_monitoring',
  misuse_case_count: 'misuse_case_count',
  misuse_amount: 'misuse_amount',
};

function errorMessage(error: unknown): string {
  if (error instanceof ReportingApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Không thể tải dữ liệu BC04.';
}

function defaultQuery(options: BC04FilterOptions): BC04Query {
  return {
    report_month: dayjs(options.period.to_month).startOf('month').format('YYYY-MM-DD'),
    page: 1,
    page_size: 20,
    sort_by: 'customer_code',
    sort_direction: 'asc',
  };
}

function misuseStatusLabel(count: number): string {
  return count > 0 ? 'Có vi phạm' : 'Không vi phạm';
}

export default function BC04Report() {
  const [options, setOptions] = useState<BC04FilterOptions | null>(null);
  const [month, setMonth] = useState<Dayjs | null>(null);
  const [branchId, setBranchId] = useState<number>();
  const [productId, setProductId] = useState<number>();
  const [customerType, setCustomerType] = useState<BC04Query['customer_type']>();
  const [monitoringStatus, setMonitoringStatus] = useState<BC04Query['monitoring_status']>();
  const [misuseStatus, setMisuseStatus] = useState<BC04Query['misuse_status']>();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState<BC04Query | null>(null);
  const [data, setData] = useState<BC04Response | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    readBC04FilterOptions(controller.signal).then(value => {
      setOptions(value);
      setMonth(dayjs(value.period.to_month).startOf('month'));
      setQuery(defaultQuery(value));
    }).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!query) return;
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    readBC04Page(query, controller.signal).then(setData).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [query]);

  const columns = useMemo<ColumnsType<BC04Item>>(() => [
    fixedColumn<BC04Item>('Chi nhánh', 'branch_name', 170),
    fixedColumn<BC04Item>('Mã khách hàng', 'customer_code', 130),
    fixedColumn<BC04Item>('Tên khách hàng', 'customer_name', 210),
    { title: 'Loại khách hàng', dataIndex: 'customer_type', width: 130, render: formatCustomerType },
    { title: 'Số hợp đồng', dataIndex: 'contract_no', width: 150, sorter: true, ellipsis: true },
    { title: 'Sản phẩm', dataIndex: 'product_name', width: 180, sorter: true, ellipsis: true },
    { title: 'Dư nợ gốc', dataIndex: 'ending_principal_balance', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Giá trị TSBĐ phân bổ', dataIndex: 'allocated_collateral_value', width: 180, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Tỷ lệ bao phủ', dataIndex: 'coverage_ratio', width: 130, align: 'right', sorter: true, render: formatPercent },
    { title: 'Số lượt kiểm tra', dataIndex: 'monthly_monitoring_count', width: 140, align: 'right', sorter: true },
    { title: 'Ngày kiểm tra gần nhất', dataIndex: 'last_monitoring_date', width: 170, sorter: true, render: formatDate },
    { title: 'Số ngày từ kiểm tra', dataIndex: 'days_since_last_monitoring', width: 150, align: 'right', sorter: true },
    { title: 'Số lượt vi phạm', dataIndex: 'misuse_case_count', width: 140, align: 'right', sorter: true },
    { title: 'Tình trạng vi phạm', dataIndex: 'misuse_status', width: 150, render: (_value: unknown, record: BC04Item) => misuseStatusLabel(record.misuse_case_count) },
    { title: 'Tiền sử dụng sai mục đích', dataIndex: 'misuse_amount', width: 190, align: 'right', sorter: true, render: formatDecimal },
  ], []);

  const handleSearch = () => {
    if (!month) return;
    setQuery({
      report_month: month.startOf('month').format('YYYY-MM-DD'),
      branch_id: branchId,
      loan_product_id: productId,
      customer_type: customerType,
      monitoring_status: monitoringStatus,
      misuse_status: misuseStatus,
      search: search.trim() || undefined,
      page: 1,
      page_size: query?.page_size ?? 20,
      sort_by: query?.sort_by ?? 'customer_code',
      sort_direction: query?.sort_direction ?? 'asc',
    });
  };

  const handleReset = () => {
    if (!options) return;
    setMonth(dayjs(options.period.to_month).startOf('month'));
    setBranchId(undefined);
    setProductId(undefined);
    setCustomerType(undefined);
    setMonitoringStatus(undefined);
    setMisuseStatus(undefined);
    setSearch('');
    setQuery(defaultQuery(options));
  };

  const handleTableChange: TableProps<BC04Item>['onChange'] = (pagination, _filters, sorter) => {
    if (!query) return;
    const currentSorter = Array.isArray(sorter) ? sorter[0] : sorter;
    const sortBy = typeof currentSorter?.field === 'string' ? SORT_FIELDS[currentSorter.field] : undefined;
    setQuery({
      ...query,
      page: pagination.current ?? 1,
      page_size: pagination.pageSize ?? query.page_size,
      sort_by: sortBy ?? query.sort_by,
      sort_direction: sortBy && currentSorter?.order === 'descend' ? 'desc' : 'asc',
    });
  };

  const handleExport = async () => {
    if (!query || !options) return;
    setExporting(true);
    setError(undefined);
    const controller = new AbortController();
    try {
      const items: BC04Item[] = [];
      let page = 1;
      let response: BC04Response | null = null;
      do {
        response = await readBC04Page({ ...query, page, page_size: 100 }, controller.signal);
        items.push(...response.items);
        page += 1;
      } while (page <= response.total_pages);
      if (!response) return;
      const branch = options.branches.find(item => Number(item.value) === branchId)?.label;
      const product = options.loan_products.find(item => Number(item.value) === productId)?.label;
      const customer = options.customer_types.find(item => item.value === customerType)?.label;
      downloadReportExcel(
        'BC04', 'Tài sản bảo đảm và kiểm tra sau giải ngân',
        ['Chi nhánh', 'Mã khách hàng', 'Tên khách hàng', 'Loại khách hàng', 'Số hợp đồng', 'Sản phẩm', 'Dư nợ gốc', 'Giá trị TSBĐ phân bổ', 'Tỷ lệ bao phủ', 'Số lượt kiểm tra', 'Ngày kiểm tra gần nhất', 'Số ngày từ kiểm tra', 'Số lượt vi phạm', 'Tình trạng vi phạm', 'Tiền sử dụng sai mục đích'],
        items.map(item => ({
          values: [item.branch_name, item.customer_code, item.customer_name, formatCustomerType(item.customer_type), item.contract_no, item.product_name, item.ending_principal_balance, item.allocated_collateral_value, item.coverage_ratio, item.monthly_monitoring_count, formatDate(item.last_monitoring_date), item.days_since_last_monitoring, item.misuse_case_count, misuseStatusLabel(item.misuse_case_count), item.misuse_amount],
          numericColumns: [6, 7, 8, 9, 11, 12, 14],
        })),
        ['TỔNG CỘNG', null, null, null, null, null, response.totals.ending_principal_balance, response.totals.allocated_collateral_value, response.totals.coverage_ratio, response.totals.monthly_monitoring_count, null, null, null, null, response.totals.misuse_amount],
        formatMonth(response.period.report_month),
        `Chi nhánh: ${branch ?? 'Tất cả'}; Sản phẩm: ${product ?? 'Tất cả'}; Loại KH: ${customer ?? 'Tất cả'}; Kiểm tra: ${monitoringStatus ?? 'Tất cả'}; Vi phạm: ${misuseStatus ?? 'Tất cả'}; Tìm kiếm: ${search || 'Không có'}`,
        'VND',
      );
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setExporting(false);
    }
  };

  const pagination: TablePaginationConfig = {
    current: data?.page ?? query?.page ?? 1,
    pageSize: data?.page_size ?? query?.page_size ?? 20,
    total: data?.total ?? 0,
    pageSizeOptions: ['20', '50', '100'],
    showSizeChanger: true,
    showTotal: total => `${total.toLocaleString('vi-VN')} dòng`,
  };

  const printSections = useMemo<PrintSection[]>(() => {
    if (!data) return [];
    const identity = [
      { label: 'Chi nhánh', align: 'left' as const },
      { label: 'Mã khách hàng', align: 'left' as const },
      { label: 'Tên khách hàng', align: 'left' as const },
      { label: 'Số hợp đồng', align: 'left' as const },
    ];
    const identityRow = (item: BC04Item) => [
      item.branch_name,
      item.customer_code,
      item.customer_name,
      item.contract_no,
    ];
    return [
      {
        title: 'Thông tin nhận diện và sản phẩm',
        columns: [
          ...identity,
          { label: 'Loại khách hàng', align: 'left' as const },
          { label: 'Sản phẩm', align: 'left' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatCustomerType(item.customer_type),
          item.product_name,
        ]),
      },
      {
        title: 'Dư nợ, tài sản bảo đảm và tỷ lệ bao phủ',
        columns: [
          ...identity,
          { label: 'Dư nợ gốc', align: 'right' as const },
          { label: 'Giá trị TSBĐ phân bổ', align: 'right' as const },
          { label: 'Tỷ lệ bao phủ', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.ending_principal_balance),
          formatDecimal(item.allocated_collateral_value),
          formatPercent(item.coverage_ratio),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          formatDecimal(data.totals.ending_principal_balance),
          formatDecimal(data.totals.allocated_collateral_value),
          formatPercent(data.totals.coverage_ratio),
        ],
      },
      {
        title: 'Kiểm tra sau giải ngân và vi phạm',
        columns: [
          ...identity,
          { label: 'Số lượt kiểm tra', align: 'right' as const },
          { label: 'Ngày kiểm tra gần nhất', align: 'left' as const },
          { label: 'Số ngày từ kiểm tra', align: 'right' as const },
          { label: 'Số lượt vi phạm', align: 'right' as const },
          { label: 'Tình trạng vi phạm', align: 'left' as const },
          { label: 'Tiền sai mục đích', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          String(item.monthly_monitoring_count),
          formatDate(item.last_monitoring_date),
          String(item.days_since_last_monitoring),
          String(item.misuse_case_count),
          misuseStatusLabel(item.misuse_case_count),
          formatDecimal(item.misuse_amount),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          String(data.totals.monthly_monitoring_count),
          '',
          '',
          '',
          '',
          formatDecimal(data.totals.misuse_amount),
        ],
      },
    ];
  }, [data]);

  return <div className="report-table-page">
    <Card className="report-filter-card" variant="borderless">
      <div className="report-table-heading">
        <div>
          <Typography.Title level={4}>Báo cáo dạng bảng</Typography.Title>
          <Typography.Text type="secondary">BC04 — Tài sản bảo đảm và kiểm tra sau giải ngân</Typography.Text>
          <ReportTermNote>
            TSBĐ phân bổ là giá trị tài sản được phân cho hợp đồng; tỷ lệ bao phủ = giá trị TSBĐ phân bổ / dư nợ gốc.
          </ReportTermNote>
        </div>
        <Typography.Text type="secondary">Đơn vị: VND</Typography.Text>
      </div>
      <Form layout="vertical" className="report-filter-form">
        <Form.Item label="Tháng báo cáo"><DatePicker picker="month" format="MM/YYYY" value={month} onChange={setMonth} disabledDate={current => !options || current.isBefore(dayjs(options.period.from_month), 'month') || current.isAfter(dayjs(options.period.to_month), 'month')} /></Form.Item>
        <Form.Item label="Chi nhánh"><Select allowClear value={branchId} onChange={setBranchId} options={options?.branches.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Sản phẩm"><Select allowClear value={productId} onChange={setProductId} options={options?.loan_products.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Loại khách hàng"><Select allowClear value={customerType} onChange={setCustomerType} options={options?.customer_types} /></Form.Item>
        <Form.Item label="Tình trạng kiểm tra"><Select allowClear value={monitoringStatus} onChange={setMonitoringStatus} options={[{ value: 'HAS_MONITORING', label: 'Có kiểm tra trong tháng' }, { value: 'NO_MONITORING', label: 'Không có kiểm tra' }]} /></Form.Item>
        <Form.Item label="Tình trạng vi phạm"><Select allowClear value={misuseStatus} onChange={setMisuseStatus} options={[{ value: 'VIOLATION_FOUND', label: 'Có vi phạm' }, { value: 'NORMAL', label: 'Không vi phạm' }]} /></Form.Item>
        <Form.Item label="Tìm kiếm"><Input value={search} onChange={event => setSearch(event.target.value)} placeholder="Khách hàng hoặc hợp đồng" allowClear /></Form.Item>
      </Form>
      <Space wrap className="report-table-actions">
        <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch} disabled={!month || !options}>Tra cứu</Button>
        <Button icon={<RedoOutlined />} onClick={handleReset}>Làm mới</Button>
        <Button icon={<DownloadOutlined />} onClick={handleExport} loading={exporting} disabled={!data || !options}>Xuất Excel</Button>
        <PrintReportButton
          disabled={!data}
          reportCode="BC04"
          title="Tài sản bảo đảm và kiểm tra sau giải ngân"
          period={data ? formatMonth(data.period.report_month) : ''}
          unit="VND"
          sections={printSections}
        />
        {data && <Typography.Text type="secondary">Kỳ: {formatMonth(data.period.report_month)}</Typography.Text>}
      </Space>
    </Card>
    {error && <Alert className="report-table-error" type="error" showIcon message={error} />}
    <Card className="report-table-card" variant="borderless">
      <Table<BC04Item>
        rowKey="loan_contract_id"
        columns={columns}
        dataSource={data?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        scroll={{ x: 2350, y: 'calc(100vh - 500px)' }}
        sticky
        locale={{ emptyText: <Empty description="Không có dữ liệu BC04" /> }}
        summary={() => data ? <Table.Summary fixed><Table.Summary.Row>
          <Table.Summary.Cell index={0} colSpan={6}>TỔNG CỘNG</Table.Summary.Cell>
          <Table.Summary.Cell index={6} align="right">{formatDecimal(data.totals.ending_principal_balance)}</Table.Summary.Cell>
          <Table.Summary.Cell index={7} align="right">{formatDecimal(data.totals.allocated_collateral_value)}</Table.Summary.Cell>
          <Table.Summary.Cell index={8} align="right">{formatPercent(data.totals.coverage_ratio)}</Table.Summary.Cell>
          <Table.Summary.Cell index={9} align="right">{data.totals.monthly_monitoring_count}</Table.Summary.Cell>
          <Table.Summary.Cell index={10} /><Table.Summary.Cell index={11} /><Table.Summary.Cell index={12} />
          <Table.Summary.Cell index={13} />
          <Table.Summary.Cell index={14} align="right">{formatDecimal(data.totals.misuse_amount)}</Table.Summary.Cell>
        </Table.Summary.Row></Table.Summary> : undefined}
      />
    </Card>
  </div>;
}
