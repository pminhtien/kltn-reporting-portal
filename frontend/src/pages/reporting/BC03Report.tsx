import { useEffect, useMemo, useState } from 'react';
import dayjs, { type Dayjs } from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Empty, Form, Input, Select,
  Space, Table, Typography,
} from 'antd';
import { DownloadOutlined, RedoOutlined, SearchOutlined } from '@ant-design/icons';
import type { ColumnsType, TablePaginationConfig, TableProps } from 'antd/es/table';
import type {
  BC03FilterOptions, BC03Item, BC03Query, BC03Response,
  BC03SortBy,
} from '../../types/reporting';
import {
  readBC03FilterOptions, readBC03Page, ReportingApiError,
} from '../../services/reportingApi';
import { downloadReportExcel } from '../../services/reportingExport';
import {
  fixedColumn, formatDate, formatDecimal, formatMonth,
  PrintReportButton, ReportTermNote, type PrintSection,
} from './reportingUi';

const SORT_FIELDS: Record<string, BC03SortBy> = {
  customer_code: 'customer_code', customer_name: 'customer_name',
  contract_no: 'contract_no', debt_note_no: 'debt_note_no',
  branch_name: 'branch_name', product_name: 'product_name',
  cum_principal_due: 'cum_principal_due',
  cum_principal_paid: 'cum_principal_paid',
  unpaid_principal_due: 'unpaid_principal_due',
  cum_interest_due: 'cum_interest_due',
  cum_interest_paid: 'cum_interest_paid',
  unpaid_interest_due: 'unpaid_interest_due',
  current_maturity_date: 'current_maturity_date',
  days_to_maturity: 'days_to_maturity',
  restructure_count: 'restructure_count',
};

function errorMessage(error: unknown): string {
  if (error instanceof ReportingApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Không thể tải dữ liệu BC03.';
}

function defaultQuery(options: BC03FilterOptions): BC03Query {
  return {
    report_month: dayjs(options.period.to_month).startOf('month').format('YYYY-MM-DD'),
    page: 1,
    page_size: 20,
    sort_by: 'customer_code',
    sort_direction: 'asc',
  };
}

export default function BC03Report() {
  const [options, setOptions] = useState<BC03FilterOptions | null>(null);
  const [month, setMonth] = useState<Dayjs | null>(null);
  const [branchId, setBranchId] = useState<number>();
  const [productId, setProductId] = useState<number>();
  const [obligationStatus, setObligationStatus] = useState<BC03Query['obligation_status']>();
  const [restructureStatus, setRestructureStatus] = useState<BC03Query['restructure_status']>();
  const [maturityRange, setMaturityRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState<BC03Query | null>(null);
  const [data, setData] = useState<BC03Response | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    readBC03FilterOptions(controller.signal).then(value => {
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
    readBC03Page(query, controller.signal).then(setData).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [query]);

  const columns = useMemo<ColumnsType<BC03Item>>(() => [
    fixedColumn<BC03Item>('Chi nhánh', 'branch_name', 170),
    fixedColumn<BC03Item>('Mã khách hàng', 'customer_code', 130),
    fixedColumn<BC03Item>('Tên khách hàng', 'customer_name', 210),
    { title: 'Số hợp đồng', dataIndex: 'contract_no', width: 150, sorter: true, ellipsis: true },
    { title: 'Số giấy nhận nợ', dataIndex: 'debt_note_no', width: 150, sorter: true, ellipsis: true },
    { title: 'Sản phẩm', dataIndex: 'product_name', width: 180, sorter: true, ellipsis: true },
    { title: 'Nghĩa vụ gốc', dataIndex: 'cum_principal_due', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Gốc đã thu', dataIndex: 'cum_principal_paid', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Gốc chưa thu', dataIndex: 'unpaid_principal_due', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Nghĩa vụ lãi', dataIndex: 'cum_interest_due', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Lãi đã thu', dataIndex: 'cum_interest_paid', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Lãi chưa thu', dataIndex: 'unpaid_interest_due', width: 150, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Ngày đáo hạn', dataIndex: 'current_maturity_date', width: 130, sorter: true, render: formatDate },
    { title: 'Ngày còn lại', dataIndex: 'days_to_maturity', width: 120, align: 'right', sorter: true },
    { title: 'Số lần cơ cấu', dataIndex: 'restructure_count', width: 120, align: 'right', sorter: true },
  ], []);

  const handleSearch = () => {
    if (!month) return;
    setQuery({
      report_month: month.startOf('month').format('YYYY-MM-DD'),
      branch_id: branchId,
      loan_product_id: productId,
      obligation_status: obligationStatus,
      restructure_status: restructureStatus,
      maturity_from: maturityRange?.[0].format('YYYY-MM-DD'),
      maturity_to: maturityRange?.[1].format('YYYY-MM-DD'),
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
    setObligationStatus(undefined);
    setRestructureStatus(undefined);
    setMaturityRange(null);
    setSearch('');
    setQuery(defaultQuery(options));
  };

  const handleTableChange: TableProps<BC03Item>['onChange'] = (pagination, _filters, sorter) => {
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
      const items: BC03Item[] = [];
      let page = 1;
      let response: BC03Response | null = null;
      do {
        response = await readBC03Page({ ...query, page, page_size: 100 }, controller.signal);
        items.push(...response.items);
        page += 1;
      } while (page <= response.total_pages);
      if (!response) return;
      const branch = options.branches.find(item => Number(item.value) === branchId)?.label;
      const product = options.loan_products.find(item => Number(item.value) === productId)?.label;
      downloadReportExcel(
        'BC03', 'Nghĩa vụ trả nợ và cơ cấu',
        ['Chi nhánh', 'Mã khách hàng', 'Tên khách hàng', 'Số hợp đồng', 'Số giấy nhận nợ', 'Sản phẩm', 'Nghĩa vụ gốc', 'Gốc đã thu', 'Gốc chưa thu', 'Nghĩa vụ lãi', 'Lãi đã thu', 'Lãi chưa thu', 'Ngày đáo hạn', 'Ngày còn lại', 'Số lần cơ cấu'],
        items.map(item => ({
          values: [item.branch_name, item.customer_code, item.customer_name, item.contract_no, item.debt_note_no, item.product_name, item.cum_principal_due, item.cum_principal_paid, item.unpaid_principal_due, item.cum_interest_due, item.cum_interest_paid, item.unpaid_interest_due, formatDate(item.current_maturity_date), item.days_to_maturity, item.restructure_count],
          numericColumns: [6, 7, 8, 9, 10, 11, 13, 14],
        })),
        ['TỔNG CỘNG', null, null, null, null, null, response.totals.cum_principal_due, response.totals.cum_principal_paid, response.totals.unpaid_principal_due, response.totals.cum_interest_due, response.totals.cum_interest_paid, response.totals.unpaid_interest_due, null, null, null],
        formatMonth(response.period.report_month),
        `Chi nhánh: ${branch ?? 'Tất cả'}; Sản phẩm: ${product ?? 'Tất cả'}; Nghĩa vụ: ${obligationStatus ?? 'Tất cả'}; Cơ cấu: ${restructureStatus ?? 'Tất cả'}; Tìm kiếm: ${search || 'Không có'}`,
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
    const identityRow = (item: BC03Item) => [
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
          { label: 'Sản phẩm', align: 'left' as const },
        ],
        rows: data.items.map(item => [...identityRow(item), item.product_name]),
      },
      {
        title: 'Nghĩa vụ gốc và gốc đã thu',
        columns: [
          ...identity,
          { label: 'Nghĩa vụ gốc', align: 'right' as const },
          { label: 'Gốc đã thu', align: 'right' as const },
          { label: 'Gốc chưa thu', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.cum_principal_due),
          formatDecimal(item.cum_principal_paid),
          formatDecimal(item.unpaid_principal_due),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          '',
          formatDecimal(data.totals.cum_principal_due),
          formatDecimal(data.totals.cum_principal_paid),
          formatDecimal(data.totals.unpaid_principal_due),
        ],
      },
      {
        title: 'Nghĩa vụ lãi, đáo hạn và cơ cấu',
        columns: [
          ...identity,
          { label: 'Nghĩa vụ lãi', align: 'right' as const },
          { label: 'Lãi đã thu', align: 'right' as const },
          { label: 'Lãi chưa thu', align: 'right' as const },
          { label: 'Ngày đáo hạn', align: 'left' as const },
          { label: 'Ngày còn lại', align: 'right' as const },
          { label: 'Số lần cơ cấu', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.cum_interest_due),
          formatDecimal(item.cum_interest_paid),
          formatDecimal(item.unpaid_interest_due),
          formatDate(item.current_maturity_date),
          String(item.days_to_maturity),
          String(item.restructure_count),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          '',
          '',
          formatDecimal(data.totals.cum_interest_due),
          formatDecimal(data.totals.cum_interest_paid),
          formatDecimal(data.totals.unpaid_interest_due),
          '',
          '',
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
          <Typography.Text type="secondary">BC03 — Nghĩa vụ trả nợ và cơ cấu</Typography.Text>
          <ReportTermNote>
            Nghĩa vụ là gốc/lãi đến hạn; đã thu là số tiền đã phân bổ cho nghĩa vụ đó; chưa thu là phần nghĩa vụ còn thiếu.
          </ReportTermNote>
        </div>
        <Typography.Text type="secondary">Đơn vị: VND</Typography.Text>
      </div>
      <Form layout="vertical" className="report-filter-form">
        <Form.Item label="Tháng báo cáo"><DatePicker picker="month" format="MM/YYYY" value={month} onChange={setMonth} disabledDate={current => !options || current.isBefore(dayjs(options.period.from_month), 'month') || current.isAfter(dayjs(options.period.to_month), 'month')} /></Form.Item>
        <Form.Item label="Chi nhánh"><Select allowClear value={branchId} onChange={setBranchId} options={options?.branches.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Sản phẩm"><Select allowClear value={productId} onChange={setProductId} options={options?.loan_products.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Tình trạng nghĩa vụ"><Select allowClear value={obligationStatus} onChange={setObligationStatus} options={[{ value: 'NO_UNPAID', label: 'Không còn chưa thu' }, { value: 'HAS_UNPAID', label: 'Còn chưa thu' }, { value: 'OVERDUE', label: 'Có gốc quá hạn' }]} /></Form.Item>
        <Form.Item label="Tình trạng cơ cấu"><Select allowClear value={restructureStatus} onChange={setRestructureStatus} options={[{ value: 'RESTRUCTURED', label: 'Đã cơ cấu' }, { value: 'NOT_RESTRUCTURED', label: 'Chưa cơ cấu' }]} /></Form.Item>
        <Form.Item label="Khoảng ngày đáo hạn"><DatePicker.RangePicker value={maturityRange} onChange={values => setMaturityRange(values?.[0] && values[1] ? [values[0], values[1]] : null)} /></Form.Item>
        <Form.Item label="Tìm kiếm"><Input value={search} onChange={event => setSearch(event.target.value)} placeholder="Khách hàng, hợp đồng hoặc giấy nhận nợ" allowClear /></Form.Item>
      </Form>
      <Space wrap className="report-table-actions">
        <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch} disabled={!month || !options}>Tra cứu</Button>
        <Button icon={<RedoOutlined />} onClick={handleReset}>Làm mới</Button>
        <Button icon={<DownloadOutlined />} onClick={handleExport} loading={exporting} disabled={!data || !options}>Xuất Excel</Button>
        <PrintReportButton
          disabled={!data}
          reportCode="BC03"
          title="Nghĩa vụ trả nợ và cơ cấu"
          period={data ? formatMonth(data.period.report_month) : ''}
          unit="VND"
          sections={printSections}
        />
        {data && <Typography.Text type="secondary">Kỳ: {formatMonth(data.period.report_month)}</Typography.Text>}
      </Space>
    </Card>
    {error && <Alert className="report-table-error" type="error" showIcon message={error} />}
    <Card className="report-table-card" variant="borderless">
      <Table<BC03Item>
        rowKey="disbursement_id"
        columns={columns}
        dataSource={data?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        scroll={{ x: 2450, y: 'calc(100vh - 500px)' }}
        sticky
        locale={{ emptyText: <Empty description="Không có dữ liệu BC03" /> }}
        summary={() => data ? <Table.Summary fixed><Table.Summary.Row>
          <Table.Summary.Cell index={0} colSpan={6}>TỔNG CỘNG</Table.Summary.Cell>
          {[
            data.totals.cum_principal_due,
            data.totals.cum_principal_paid,
            data.totals.unpaid_principal_due,
            data.totals.cum_interest_due,
            data.totals.cum_interest_paid,
            data.totals.unpaid_interest_due,
          ].map((value, index) => <Table.Summary.Cell key={index} index={6 + index} align="right">{formatDecimal(value)}</Table.Summary.Cell>)}
          <Table.Summary.Cell index={12} />
          <Table.Summary.Cell index={13} />
          <Table.Summary.Cell index={14} />
        </Table.Summary.Row></Table.Summary> : undefined}
      />
    </Card>
  </div>;
}
