import { useEffect, useMemo, useState } from 'react';
import dayjs, { type Dayjs } from 'dayjs';
import {
  Alert,
  Button,
  Card,
  DatePicker,
  Empty,
  Form,
  Input,
  Select,
  Space,
  Table,
  Typography,
} from 'antd';
import {
  DownloadOutlined,
  RedoOutlined,
  SearchOutlined,
} from '@ant-design/icons';
import type { ColumnsType, TablePaginationConfig, TableProps } from 'antd/es/table';
import type {
  BC01CustomerType,
  BC01FilterOptions,
  BC01Item,
  BC01Query,
  BC01Response,
  BC01SortBy,
  BC01SortDirection,
} from '../types/reporting';
import {
  readBC01FilterOptions,
  readBC01Page,
  ReportingApiError,
} from '../services/reportingApi';
import { downloadBC01Excel } from '../services/reportingExport';
import BC02Report from './reporting/BC02Report';
import BC03Report from './reporting/BC03Report';
import BC04Report from './reporting/BC04Report';
import BC05Report from './reporting/BC05Report';
import {
  PrintReportButton,
  ReportTermNote,
  type PrintSection,
} from './reporting/reportingUi';


const REPORT_OPTIONS = [
  { value: 'BC01', label: 'BC01 — Quy mô và biến động dư nợ' },
  { value: 'BC02', label: 'BC02 — Chất lượng tín dụng' },
  { value: 'BC03', label: 'BC03 — Nghĩa vụ trả nợ và cơ cấu' },
  { value: 'BC04', label: 'BC04 — Tài sản bảo đảm và kiểm tra' },
  { value: 'BC05', label: 'BC05 — Hoạt động QTDND' },
];

const SORT_FIELDS: Record<string, BC01SortBy> = {
  customer_code: 'customer_code',
  customer_name: 'customer_name',
  contract_no: 'contract_no',
  debt_note_no: 'debt_note_no',
  branch_name: 'branch_name',
  product_name: 'product_name',
  opening_balance: 'opening_balance',
  disbursement_amount: 'disbursement_amount',
  principal_collected: 'principal_collected',
  ending_balance: 'ending_balance',
  balance_change: 'balance_change',
};

function formatDecimal(value: string): string {
  const normalized = value.trim();
  const negative = normalized.startsWith('-');
  const unsigned = negative ? normalized.slice(1) : normalized;
  const [whole, fraction] = unsigned.split('.');
  const formatted = new Intl.NumberFormat('vi-VN').format(BigInt(whole || '0'));
  const result = fraction ? `${formatted},${fraction}` : formatted;
  return negative ? `-${result}` : result;
}

function formatCustomerType(value: BC01CustomerType): string {
  if (value === 'INDIVIDUAL') return 'Cá nhân';
  if (value === 'CORPORATE') return 'Doanh nghiệp';
  return 'QTDND';
}

function errorMessage(error: unknown): string {
  if (error instanceof ReportingApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Không thể tải dữ liệu báo cáo.';
}

function defaultQuery(
  options: BC01FilterOptions,
  page = 1,
  pageSize = 20,
): BC01Query {
  const latest = dayjs(options.period.to_month).startOf('month');
  return {
    from_month: latest.format('YYYY-MM-DD'),
    to_month: latest.format('YYYY-MM-DD'),
    page,
    page_size: pageSize,
    sort_by: 'customer_code',
    sort_direction: 'asc',
  };
}

function BC01Report() {
  const [filterOptions, setFilterOptions] = useState<BC01FilterOptions | null>(null);
  const [range, setRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [branchId, setBranchId] = useState<number>();
  const [customerType, setCustomerType] = useState<BC01CustomerType>();
  const [productId, setProductId] = useState<number>();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState<BC01Query | null>(null);
  const [data, setData] = useState<BC01Response | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    readBC01FilterOptions(controller.signal)
      .then(options => {
        setFilterOptions(options);
        const latest = dayjs(options.period.to_month).startOf('month');
        setRange([latest, latest]);
        setQuery(defaultQuery(options));
      })
      .catch(reason => {
        if (!controller.signal.aborted) setError(errorMessage(reason));
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!query) return;
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    readBC01Page(query, controller.signal)
      .then(response => setData(response))
      .catch(reason => {
        if (!controller.signal.aborted) setError(errorMessage(reason));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [query]);

  const columns = useMemo<ColumnsType<BC01Item>>(() => [
    {
      title: 'Chi nhánh',
      dataIndex: 'branch_name',
      key: 'branch_name',
      width: 170,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Mã khách hàng',
      dataIndex: 'customer_code',
      key: 'customer_code',
      width: 130,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Tên khách hàng',
      dataIndex: 'customer_name',
      key: 'customer_name',
      width: 210,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Loại khách hàng',
      dataIndex: 'customer_type',
      key: 'customer_type',
      width: 130,
      render: (value: BC01CustomerType) => formatCustomerType(value),
    },
    {
      title: 'Số hợp đồng',
      dataIndex: 'contract_no',
      key: 'contract_no',
      width: 150,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Số giấy nhận nợ',
      dataIndex: 'debt_note_no',
      key: 'debt_note_no',
      width: 150,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Sản phẩm tín dụng',
      dataIndex: 'product_name',
      key: 'product_name',
      width: 180,
      sorter: true,
      ellipsis: true,
    },
    {
      title: 'Dư nợ đầu kỳ',
      dataIndex: 'opening_balance',
      key: 'opening_balance',
      width: 150,
      align: 'right',
      sorter: true,
      render: (value: string) => formatDecimal(value),
    },
    {
      title: 'Giải ngân trong kỳ',
      dataIndex: 'disbursement_amount',
      key: 'disbursement_amount',
      width: 155,
      align: 'right',
      sorter: true,
      render: (value: string) => formatDecimal(value),
    },
    {
      title: 'Thu nợ gốc trong kỳ',
      dataIndex: 'principal_collected',
      key: 'principal_collected',
      width: 170,
      align: 'right',
      sorter: true,
      render: (value: string) => formatDecimal(value),
    },
    {
      title: 'Dư nợ cuối kỳ',
      dataIndex: 'ending_balance',
      key: 'ending_balance',
      width: 150,
      align: 'right',
      sorter: true,
      render: (value: string) => formatDecimal(value),
    },
    {
      title: 'Biến động dư nợ',
      dataIndex: 'balance_change',
      key: 'balance_change',
      width: 155,
      align: 'right',
      sorter: true,
      render: (value: string) => formatDecimal(value),
    },
  ], []);

  const handleSearch = () => {
    if (!range) return;
    setQuery({
      from_month: range[0].startOf('month').format('YYYY-MM-DD'),
      to_month: range[1].startOf('month').format('YYYY-MM-DD'),
      branch_id: branchId,
      loan_product_id: productId,
      customer_type: customerType,
      search: search.trim() || undefined,
      page: 1,
      page_size: query?.page_size ?? 20,
      sort_by: query?.sort_by ?? 'customer_code',
      sort_direction: query?.sort_direction ?? 'asc',
    });
  };

  const handleReset = () => {
    if (!filterOptions) return;
    const latest = dayjs(filterOptions.period.to_month).startOf('month');
    setRange([latest, latest]);
    setBranchId(undefined);
    setCustomerType(undefined);
    setProductId(undefined);
    setSearch('');
    setQuery(defaultQuery(filterOptions));
  };

  const handleTableChange: TableProps<BC01Item>['onChange'] = (
    pagination,
    _filters,
    sorter,
  ) => {
    if (!query) return;
    const currentSorter = Array.isArray(sorter) ? sorter[0] : sorter;
    const sortBy = typeof currentSorter?.field === 'string'
      ? SORT_FIELDS[currentSorter.field]
      : undefined;
    const sortDirection: BC01SortDirection = currentSorter?.order === 'descend'
      ? 'desc'
      : 'asc';
    setQuery({
      ...query,
      page: pagination.current ?? 1,
      page_size: pagination.pageSize ?? query.page_size,
      sort_by: sortBy ?? query.sort_by,
      sort_direction: sortBy ? sortDirection : query.sort_direction,
    });
  };

  const handleExport = async () => {
    if (!query || !filterOptions) return;
    setExporting(true);
    setError(undefined);
    const controller = new AbortController();
    try {
      const items: BC01Item[] = [];
      let page = 1;
      let response: BC01Response | null = null;
      do {
        response = await readBC01Page(
          { ...query, page, page_size: 100 },
          controller.signal,
        );
        items.push(...response.items);
        page += 1;
      } while (response && page <= response.total_pages);

      if (!response) return;
      const branchLabel = filterOptions.branches.find(
        option => Number(option.value) === branchId,
      )?.label;
      const productLabel = filterOptions.loan_products.find(
        option => Number(option.value) === productId,
      )?.label;
      const customerTypeLabel = filterOptions.customer_types.find(
        option => option.value === customerType,
      )?.label;
      downloadBC01Excel(items, response.totals, response.period, {
        branch: branchLabel,
        customerType: customerTypeLabel,
        product: productLabel,
        search: search.trim() || undefined,
      });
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

  const periodLabel = data
    ? `${dayjs(data.period.from_month).format('MM/YYYY')} - ${dayjs(data.period.to_month).format('MM/YYYY')}`
    : '';

  const printSections = useMemo<PrintSection[]>(() => {
    if (!data) return [];
    const identity = [
      { label: 'Chi nhánh', align: 'left' as const },
      { label: 'Mã khách hàng', align: 'left' as const },
      { label: 'Tên khách hàng', align: 'left' as const },
      { label: 'Số hợp đồng', align: 'left' as const },
      { label: 'Số giấy nhận nợ', align: 'left' as const },
    ];
    const identityRow = (item: BC01Item) => [
      item.branch_name,
      item.customer_code,
      item.customer_name,
      item.contract_no,
      item.debt_note_no,
    ];
    return [
      {
        title: 'Thông tin nhận diện và sản phẩm',
        columns: [
          ...identity,
          { label: 'Loại khách hàng', align: 'left' as const },
          { label: 'Sản phẩm tín dụng', align: 'left' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatCustomerType(item.customer_type),
          item.product_name,
        ]),
      },
      {
        title: 'Biến động dư nợ',
        columns: [
          ...identity,
          { label: 'Dư nợ đầu kỳ', align: 'right' as const },
          { label: 'Giải ngân trong kỳ', align: 'right' as const },
          { label: 'Thu nợ gốc trong kỳ', align: 'right' as const },
          { label: 'Dư nợ cuối kỳ', align: 'right' as const },
          { label: 'Biến động dư nợ', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.opening_balance),
          formatDecimal(item.disbursement_amount),
          formatDecimal(item.principal_collected),
          formatDecimal(item.ending_balance),
          formatDecimal(item.balance_change),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          '',
          formatDecimal(data.totals.opening_balance),
          formatDecimal(data.totals.disbursement_amount),
          formatDecimal(data.totals.principal_collected),
          formatDecimal(data.totals.ending_balance),
          formatDecimal(data.totals.balance_change),
        ],
      },
    ];
  }, [data]);

  return <div className="report-table-page">
    <Card className="report-filter-card" variant="borderless">
      <div className="report-table-heading">
        <div>
          <Typography.Title level={4}>Báo cáo dạng bảng</Typography.Title>
          <Typography.Text type="secondary">
            BC01 — Quy mô và biến động dư nợ
          </Typography.Text>
          <ReportTermNote>
            Dư nợ đầu kỳ là dư nợ cuối kỳ tháng trước; giải ngân, thu gốc và dư nợ cuối kỳ được tính theo kỳ báo cáo.
          </ReportTermNote>
        </div>
        <Typography.Text type="secondary">Đơn vị: VND</Typography.Text>
      </div>

      <Form layout="vertical" className="report-filter-form">
        <Form.Item label="Khoảng thời gian báo cáo">
          <DatePicker.RangePicker
            picker="month"
            format="MM/YYYY"
            value={range}
            onChange={values => {
              if (values?.[0] && values[1]) setRange([values[0], values[1]]);
              else setRange(null);
            }}
            disabledDate={current => {
              if (!filterOptions) return false;
              const from = dayjs(filterOptions.period.from_month).startOf('month');
              const to = dayjs(filterOptions.period.to_month).startOf('month');
              return current.isBefore(from, 'month') || current.isAfter(to, 'month');
            }}
          />
        </Form.Item>
        <Form.Item label="Chi nhánh">
          <Select
            allowClear
            placeholder="Tất cả chi nhánh"
            value={branchId}
            onChange={setBranchId}
            options={filterOptions?.branches.map(option => ({
              value: Number(option.value),
              label: option.label,
            }))}
          />
        </Form.Item>
        <Form.Item label="Loại khách hàng">
          <Select
            allowClear
            placeholder="Tất cả loại khách hàng"
            value={customerType}
            onChange={setCustomerType}
            options={filterOptions?.customer_types.map(option => ({
              value: option.value,
              label: option.label,
            }))}
          />
        </Form.Item>
        <Form.Item label="Sản phẩm tín dụng">
          <Select
            allowClear
            placeholder="Tất cả sản phẩm"
            value={productId}
            onChange={setProductId}
            options={filterOptions?.loan_products.map(option => ({
              value: Number(option.value),
              label: option.label,
            }))}
          />
        </Form.Item>
        <Form.Item label="Tìm kiếm">
          <Input
            value={search}
            onChange={event => setSearch(event.target.value)}
            placeholder="Mã khách hàng, tên, hợp đồng hoặc giấy nhận nợ"
            allowClear
          />
        </Form.Item>
      </Form>

      <Space wrap className="report-table-actions">
        <Button
          type="primary"
          icon={<SearchOutlined />}
          onClick={handleSearch}
          disabled={!range || !filterOptions}
        >
          Tra cứu
        </Button>
        <Button icon={<RedoOutlined />} onClick={handleReset}>
          Làm mới
        </Button>
        <Button
          icon={<DownloadOutlined />}
          onClick={handleExport}
          loading={exporting}
          disabled={!data || !filterOptions}
        >
          Xuất Excel
        </Button>
        <PrintReportButton
          disabled={!data}
          reportCode="BC01"
          title="Quy mô và biến động dư nợ"
          period={periodLabel}
          unit="VND"
          sections={printSections}
        />
        {periodLabel && <Typography.Text type="secondary">Kỳ: {periodLabel}</Typography.Text>}
      </Space>
    </Card>

    {error && <Alert className="report-table-error" type="error" showIcon message={error} />}

    <Card className="report-table-card" variant="borderless">
      <Table<BC01Item>
        rowKey="disbursement_id"
        columns={columns}
        dataSource={data?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        scroll={{ x: 1800, y: 'calc(100vh - 430px)' }}
        sticky
        locale={{ emptyText: <Empty description="Không có dữ liệu BC01" /> }}
        summary={() => data ? <Table.Summary fixed>
          <Table.Summary.Row>
            <Table.Summary.Cell index={0} colSpan={7}>TỔNG CỘNG</Table.Summary.Cell>
            <Table.Summary.Cell index={7} align="right">{formatDecimal(data.totals.opening_balance)}</Table.Summary.Cell>
            <Table.Summary.Cell index={8} align="right">{formatDecimal(data.totals.disbursement_amount)}</Table.Summary.Cell>
            <Table.Summary.Cell index={9} align="right">{formatDecimal(data.totals.principal_collected)}</Table.Summary.Cell>
            <Table.Summary.Cell index={10} align="right">{formatDecimal(data.totals.ending_balance)}</Table.Summary.Cell>
            <Table.Summary.Cell index={11} align="right">{formatDecimal(data.totals.balance_change)}</Table.Summary.Cell>
          </Table.Summary.Row>
        </Table.Summary> : undefined}
      />
    </Card>
  </div>;
}

type ReportCode = 'BC01' | 'BC02' | 'BC03' | 'BC04' | 'BC05';

export default function ReportTablePage() {
  const [reportCode, setReportCode] = useState<ReportCode>('BC01');

  return <div className="report-table-shell">
    <Card className="report-selector-card" variant="borderless">
      <Form layout="vertical">
        <Form.Item label="Loại báo cáo">
          <Select
            value={reportCode}
            options={REPORT_OPTIONS}
            onChange={setReportCode}
          />
        </Form.Item>
      </Form>
    </Card>
    {reportCode === 'BC01' && <BC01Report />}
    {reportCode === 'BC02' && <BC02Report />}
    {reportCode === 'BC03' && <BC03Report />}
    {reportCode === 'BC04' && <BC04Report />}
    {reportCode === 'BC05' && <BC05Report />}
  </div>;
}
