import { useEffect, useMemo, useState } from 'react';
import dayjs, { type Dayjs } from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Empty, Form, Input, InputNumber,
  Select, Space, Table, Typography,
} from 'antd';
import { DownloadOutlined, RedoOutlined, SearchOutlined } from '@ant-design/icons';
import type { ColumnsType, TablePaginationConfig, TableProps } from 'antd/es/table';
import type {
  BC02FilterOptions, BC02Item, BC02Query, BC02Response,
  BC02SortBy,
} from '../../types/reporting';
import {
  readBC02FilterOptions, readBC02Page, ReportingApiError,
} from '../../services/reportingApi';
import { downloadReportExcel } from '../../services/reportingExport';
import {
  fixedColumn, formatCustomerType, formatDecimal, formatMonth, formatPercent,
  PrintReportButton, ReportTermNote, type PrintSection,
} from './reportingUi';

const SORT_FIELDS: Record<string, BC02SortBy> = {
  customer_code: 'customer_code',
  customer_name: 'customer_name',
  contract_no: 'contract_no',
  debt_note_no: 'debt_note_no',
  branch_name: 'branch_name',
  product_name: 'product_name',
  ending_balance: 'ending_balance',
  debt_group_code: 'debt_group_code',
  bad_debt_amount: 'bad_debt_amount',
  overdue_principal_amount: 'overdue_principal_amount',
  dpd: 'dpd',
};

function errorMessage(error: unknown): string {
  if (error instanceof ReportingApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Không thể tải dữ liệu BC02.';
}

function defaultQuery(options: BC02FilterOptions): BC02Query {
  const month = dayjs(options.period.to_month).startOf('month');
  return {
    report_month: month.format('YYYY-MM-DD'),
    page: 1,
    page_size: 20,
    sort_by: 'customer_code',
    sort_direction: 'asc',
  };
}

function rowRatio(numerator: string, denominator: string): string {
  const divisor = Number(denominator);
  if (divisor === 0) return '—';
  return formatPercent(String(Number(numerator) / divisor));
}

export default function BC02Report() {
  const [options, setOptions] = useState<BC02FilterOptions | null>(null);
  const [month, setMonth] = useState<Dayjs | null>(null);
  const [branchId, setBranchId] = useState<number>();
  const [productId, setProductId] = useState<number>();
  const [customerType, setCustomerType] = useState<BC02Query['customer_type']>();
  const [debtGroup, setDebtGroup] = useState<number>();
  const [dpdMin, setDpdMin] = useState<number>();
  const [dpdMax, setDpdMax] = useState<number>();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState<BC02Query | null>(null);
  const [data, setData] = useState<BC02Response | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    readBC02FilterOptions(controller.signal).then(value => {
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
    readBC02Page(query, controller.signal).then(setData).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [query]);

  const columns = useMemo<ColumnsType<BC02Item>>(() => [
    fixedColumn<BC02Item>('Chi nhánh', 'branch_name', 170),
    fixedColumn<BC02Item>('Mã khách hàng', 'customer_code', 130),
    fixedColumn<BC02Item>('Tên khách hàng', 'customer_name', 210),
    { title: 'Loại khách hàng', dataIndex: 'customer_type', width: 130, render: formatCustomerType },
    { title: 'Số hợp đồng', dataIndex: 'contract_no', width: 150, sorter: true, ellipsis: true },
    { title: 'Số giấy nhận nợ', dataIndex: 'debt_note_no', width: 150, sorter: true, ellipsis: true },
    { title: 'Sản phẩm', dataIndex: 'product_name', width: 180, sorter: true, ellipsis: true },
    { title: 'Dư nợ gốc', dataIndex: 'ending_balance', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Nhóm nợ', dataIndex: 'debt_group_code', width: 100, align: 'center', sorter: true },
    { title: 'Nhóm nợ tháng trước', dataIndex: 'previous_debt_group_code', width: 160, align: 'center', sorter: true, render: (value: number | null) => value ?? '—' },
    { title: 'Dư nợ xấu', dataIndex: 'bad_debt_amount', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Gốc quá hạn', dataIndex: 'overdue_principal_amount', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Tỷ lệ nợ xấu', dataIndex: 'bad_debt_ratio', width: 130, align: 'right', render: (_value: unknown, record: BC02Item) => rowRatio(record.bad_debt_amount, record.ending_balance) },
    { title: 'Tỷ lệ gốc quá hạn', dataIndex: 'overdue_ratio', width: 150, align: 'right', render: (_value: unknown, record: BC02Item) => rowRatio(record.overdue_principal_amount, record.ending_balance) },
    { title: 'DPD', dataIndex: 'dpd', width: 90, align: 'right', sorter: true },
  ], []);

  const handleSearch = () => {
    if (!month) return;
    setQuery({
      report_month: month.startOf('month').format('YYYY-MM-DD'),
      branch_id: branchId,
      loan_product_id: productId,
      customer_type: customerType,
      debt_group: debtGroup,
      dpd_min: dpdMin,
      dpd_max: dpdMax,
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
    setDebtGroup(undefined);
    setDpdMin(undefined);
    setDpdMax(undefined);
    setSearch('');
    setQuery(defaultQuery(options));
  };

  const handleTableChange: TableProps<BC02Item>['onChange'] = (pagination, _filters, sorter) => {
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
      const items: BC02Item[] = [];
      let page = 1;
      let response: BC02Response | null = null;
      do {
        response = await readBC02Page({ ...query, page, page_size: 100 }, controller.signal);
        items.push(...response.items);
        page += 1;
      } while (page <= response.total_pages);
      if (!response) return;
      const branch = options.branches.find(item => Number(item.value) === branchId)?.label;
      const product = options.loan_products.find(item => Number(item.value) === productId)?.label;
      const customer = options.customer_types.find(item => item.value === customerType)?.label;
      downloadReportExcel(
        'BC02', 'Chất lượng tín dụng',
        ['Chi nhánh', 'Mã khách hàng', 'Tên khách hàng', 'Loại khách hàng', 'Số hợp đồng', 'Số giấy nhận nợ', 'Sản phẩm', 'Dư nợ gốc', 'Nhóm nợ', 'Nhóm nợ tháng trước', 'Dư nợ xấu', 'Gốc quá hạn', 'Tỷ lệ nợ xấu', 'Tỷ lệ gốc quá hạn', 'DPD'],
        items.map(item => ({
          values: [item.branch_name, item.customer_code, item.customer_name, formatCustomerType(item.customer_type), item.contract_no, item.debt_note_no, item.product_name, item.ending_balance, item.debt_group_code, item.previous_debt_group_code, item.bad_debt_amount, item.overdue_principal_amount, rowRatio(item.bad_debt_amount, item.ending_balance), rowRatio(item.overdue_principal_amount, item.ending_balance), item.dpd],
          numericColumns: [7, 8, 9, 10, 11, 14],
        })),
        ['TỔNG CỘNG', null, null, null, null, null, null, response.totals.ending_balance, null, null, response.totals.bad_debt_amount, response.totals.overdue_principal_amount, formatPercent(response.totals.bad_debt_ratio), formatPercent(response.totals.overdue_ratio), null],
        formatMonth(response.period.report_month),
        `Chi nhánh: ${branch ?? 'Tất cả'}; Sản phẩm: ${product ?? 'Tất cả'}; Loại KH: ${customer ?? 'Tất cả'}; Nhóm nợ: ${debtGroup ?? 'Tất cả'}; DPD: ${dpdMin ?? 'Tất cả'}-${dpdMax ?? 'Tất cả'}; Tìm kiếm: ${search || 'Không có'}`,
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
      { label: 'Số giấy nhận nợ', align: 'left' as const },
    ];
    const identityRow = (item: BC02Item) => [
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
          { label: 'Sản phẩm', align: 'left' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatCustomerType(item.customer_type),
          item.product_name,
        ]),
      },
      {
        title: 'Dư nợ và nhóm nợ',
        columns: [
          ...identity,
          { label: 'Dư nợ gốc', align: 'right' as const },
          { label: 'Nhóm nợ', align: 'center' as const },
          { label: 'Nhóm nợ tháng trước', align: 'center' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.ending_balance),
          String(item.debt_group_code),
          item.previous_debt_group_code === null ? '—' : String(item.previous_debt_group_code),
        ]),
      },
      {
        title: 'Nợ xấu, gốc quá hạn và DPD',
        columns: [
          ...identity,
          { label: 'Dư nợ xấu', align: 'right' as const },
          { label: 'Gốc quá hạn', align: 'right' as const },
          { label: 'Tỷ lệ nợ xấu', align: 'right' as const },
          { label: 'Tỷ lệ gốc quá hạn', align: 'right' as const },
          { label: 'DPD', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.bad_debt_amount),
          formatDecimal(item.overdue_principal_amount),
          rowRatio(item.bad_debt_amount, item.ending_balance),
          rowRatio(item.overdue_principal_amount, item.ending_balance),
          String(item.dpd),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          '',
          formatDecimal(data.totals.bad_debt_amount),
          formatDecimal(data.totals.overdue_principal_amount),
          formatPercent(data.totals.bad_debt_ratio),
          formatPercent(data.totals.overdue_ratio),
          '',
        ],
      },
    ];
  }, [data]);

  return <div className="report-table-page">
    <Card className="report-filter-card" variant="borderless">
      <div className="report-table-heading">
        <div>
          <Typography.Title level={4}>Báo cáo dạng bảng</Typography.Title>
          <Typography.Text type="secondary">BC02 — Chất lượng tín dụng</Typography.Text>
          <ReportTermNote>
            DPD là số ngày quá hạn; nợ xấu thuộc nhóm nợ 3, 4, 5. Tỷ lệ nợ xấu và gốc quá hạn được tính trên dư nợ gốc.
          </ReportTermNote>
        </div>
        <Typography.Text type="secondary">Đơn vị: VND</Typography.Text>
      </div>
      <Form layout="vertical" className="report-filter-form">
        <Form.Item label="Tháng báo cáo"><DatePicker picker="month" format="MM/YYYY" value={month} onChange={setMonth} disabledDate={current => !options || current.isBefore(dayjs(options.period.from_month), 'month') || current.isAfter(dayjs(options.period.to_month), 'month')} /></Form.Item>
        <Form.Item label="Chi nhánh"><Select allowClear value={branchId} onChange={setBranchId} options={options?.branches.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Sản phẩm"><Select allowClear value={productId} onChange={setProductId} options={options?.loan_products.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Loại khách hàng"><Select allowClear value={customerType} onChange={setCustomerType} options={options?.customer_types} /></Form.Item>
        <Form.Item label="Nhóm nợ"><Select allowClear value={debtGroup} onChange={setDebtGroup} options={options?.debt_groups.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="DPD từ"><InputNumber min={0} value={dpdMin} onChange={value => setDpdMin(value ?? undefined)} /></Form.Item>
        <Form.Item label="DPD đến"><InputNumber min={0} value={dpdMax} onChange={value => setDpdMax(value ?? undefined)} /></Form.Item>
        <Form.Item label="Tìm kiếm"><Input value={search} onChange={event => setSearch(event.target.value)} placeholder="Khách hàng, hợp đồng hoặc giấy nhận nợ" allowClear /></Form.Item>
      </Form>
      <Space wrap className="report-table-actions">
        <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch} disabled={!month || !options}>Tra cứu</Button>
        <Button icon={<RedoOutlined />} onClick={handleReset}>Làm mới</Button>
        <Button icon={<DownloadOutlined />} onClick={handleExport} loading={exporting} disabled={!data || !options}>Xuất Excel</Button>
        <PrintReportButton
          disabled={!data}
          reportCode="BC02"
          title="Chất lượng tín dụng"
          period={data ? formatMonth(data.period.report_month) : ''}
          unit="VND"
          sections={printSections}
        />
        {data && <Typography.Text type="secondary">Kỳ: {formatMonth(data.period.report_month)}</Typography.Text>}
      </Space>
    </Card>
    {error && <Alert className="report-table-error" type="error" showIcon message={error} />}
    <Card className="report-table-card" variant="borderless">
      <Table<BC02Item>
        rowKey="disbursement_id"
        columns={columns}
        dataSource={data?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        scroll={{ x: 2350, y: 'calc(100vh - 500px)' }}
        sticky
        locale={{ emptyText: <Empty description="Không có dữ liệu BC02" /> }}
        summary={() => data ? <Table.Summary fixed><Table.Summary.Row>
          <Table.Summary.Cell index={0} colSpan={7}>TỔNG CỘNG</Table.Summary.Cell>
          <Table.Summary.Cell index={7} align="right">{formatDecimal(data.totals.ending_balance)}</Table.Summary.Cell>
          <Table.Summary.Cell index={8} /><Table.Summary.Cell index={9} />
          <Table.Summary.Cell index={10} align="right">{formatDecimal(data.totals.bad_debt_amount)}</Table.Summary.Cell>
          <Table.Summary.Cell index={11} align="right">{formatDecimal(data.totals.overdue_principal_amount)}</Table.Summary.Cell>
          <Table.Summary.Cell index={12} align="right">{formatPercent(data.totals.bad_debt_ratio)}</Table.Summary.Cell>
          <Table.Summary.Cell index={13} align="right">{formatPercent(data.totals.overdue_ratio)}</Table.Summary.Cell>
          <Table.Summary.Cell index={14} />
        </Table.Summary.Row></Table.Summary> : undefined}
      />
    </Card>
  </div>;
}
