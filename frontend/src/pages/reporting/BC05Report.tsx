import { useEffect, useMemo, useState } from 'react';
import dayjs, { type Dayjs } from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Empty, Form, Input, Select,
  Space, Table, Typography,
} from 'antd';
import { DownloadOutlined, RedoOutlined, SearchOutlined } from '@ant-design/icons';
import type { ColumnsType, TablePaginationConfig, TableProps } from 'antd/es/table';
import type {
  BC05FilterOptions, BC05Item, BC05Query, BC05Response,
  BC05SortBy,
} from '../../types/reporting';
import {
  readBC05FilterOptions, readBC05Page, ReportingApiError,
} from '../../services/reportingApi';
import { downloadReportExcel } from '../../services/reportingExport';
import {
  fixedColumn, formatDate, formatDecimal, formatMonth,
  formatPercent, formatPercentagePoints, PrintReportButton, ReportTermNote,
  type PrintSection,
} from './reportingUi';

const SORT_FIELDS: Record<string, BC05SortBy> = {
  customer_code: 'customer_code', customer_name: 'customer_name',
  qtdnd_code: 'qtdnd_code', branch_name: 'branch_name',
  coopbank_outstanding: 'coopbank_outstanding',
  own_total_outstanding: 'own_total_outstanding',
  own_overdue_amount: 'own_overdue_amount',
  own_bad_debt_amount: 'own_bad_debt_amount',
  own_npl_ratio: 'own_npl_ratio',
  capital_adequacy_ratio: 'capital_adequacy_ratio',
  internal_credit_rating: 'internal_credit_rating',
  actual_observation_date: 'actual_observation_date',
};

function errorMessage(error: unknown): string {
  if (error instanceof ReportingApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Không thể tải dữ liệu BC05.';
}

function defaultQuery(options: BC05FilterOptions): BC05Query {
  return {
    report_month: dayjs(options.period.to_month).startOf('month').format('YYYY-MM-DD'),
    page: 1,
    page_size: 20,
    sort_by: 'customer_code',
    sort_direction: 'asc',
  };
}

function branchLabel(item: BC05Item): string {
  if (item.branch_name) return item.branch_name;
  if (item.branch_count > 1) return 'Nhiều chi nhánh';
  return 'Chưa xác định';
}

export default function BC05Report() {
  const [options, setOptions] = useState<BC05FilterOptions | null>(null);
  const [month, setMonth] = useState<Dayjs | null>(null);
  const [branchId, setBranchId] = useState<number>();
  const [qtdndId, setQtdndId] = useState<number>();
  const [operatingStatus, setOperatingStatus] = useState<string>();
  const [creditRating, setCreditRating] = useState<string>();
  const [complianceStatus, setComplianceStatus] = useState<string>();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState<BC05Query | null>(null);
  const [data, setData] = useState<BC05Response | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    readBC05FilterOptions(controller.signal).then(value => {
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
    readBC05Page(query, controller.signal).then(setData).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [query]);

  const columns = useMemo<ColumnsType<BC05Item>>(() => [
    {
      title: 'Chi nhánh quản lý',
      dataIndex: 'branch_name',
      key: 'branch_name',
      width: 190,
      fixed: 'left',
      sorter: true,
      ellipsis: true,
      render: (_value: string | null, record: BC05Item) => branchLabel(record),
    },
    fixedColumn<BC05Item>('Mã QTDND', 'qtdnd_code', 130),
    fixedColumn<BC05Item>('Tên QTDND', 'customer_name', 230),
    { title: 'Mã khách hàng', dataIndex: 'customer_code', width: 130, sorter: true, ellipsis: true },
    { title: 'Dư nợ Co-opBank', dataIndex: 'coopbank_outstanding', width: 170, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Tổng dư nợ tự cho vay', dataIndex: 'own_total_outstanding', width: 180, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Nợ quá hạn tự cho vay', dataIndex: 'own_overdue_amount', width: 180, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Nợ xấu tự cho vay', dataIndex: 'own_bad_debt_amount', width: 170, align: 'right', sorter: true, render: formatDecimal },
    { title: 'Tỷ lệ nợ xấu', dataIndex: 'own_npl_ratio', width: 130, align: 'right', sorter: true, render: formatPercent },
    { title: 'CAR', dataIndex: 'capital_adequacy_ratio', width: 100, align: 'right', sorter: true, render: formatPercentagePoints },
    { title: 'Xếp hạng', dataIndex: 'internal_credit_rating', width: 110, sorter: true, ellipsis: true },
    { title: 'Trạng thái hoạt động', dataIndex: 'operating_status', width: 150, sorter: true, ellipsis: true },
    { title: 'Trạng thái can thiệp', dataIndex: 'intervention_status', width: 150, sorter: true, ellipsis: true },
    { title: 'Tuân thủ báo cáo', dataIndex: 'reporting_compliance_status', width: 150, sorter: true, ellipsis: true },
    { title: 'Ngày quan sát', dataIndex: 'actual_observation_date', width: 140, sorter: true, render: formatDate },
    { title: 'Số chi nhánh', dataIndex: 'branch_count', width: 120, align: 'right' },
  ], []);

  const handleSearch = () => {
    if (!month) return;
    setQuery({
      report_month: month.startOf('month').format('YYYY-MM-DD'),
      branch_id: branchId,
      qtdnd_customer_id: qtdndId,
      operating_status: operatingStatus,
      credit_rating: creditRating,
      compliance_status: complianceStatus,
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
    setQtdndId(undefined);
    setOperatingStatus(undefined);
    setCreditRating(undefined);
    setComplianceStatus(undefined);
    setSearch('');
    setQuery(defaultQuery(options));
  };

  const handleTableChange: TableProps<BC05Item>['onChange'] = (pagination, _filters, sorter) => {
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
      const items: BC05Item[] = [];
      let page = 1;
      let response: BC05Response | null = null;
      do {
        response = await readBC05Page({ ...query, page, page_size: 100 }, controller.signal);
        items.push(...response.items);
        page += 1;
      } while (page <= response.total_pages);
      if (!response) return;
      const branch = options.branches.find(item => Number(item.value) === branchId)?.label;
      const qtdnd = options.qtdnds.find(item => Number(item.value) === qtdndId)?.label;
      downloadReportExcel(
        'BC05', 'Hoạt động QTDND',
        ['Chi nhánh quản lý', 'Mã QTDND', 'Tên QTDND', 'Mã khách hàng', 'Dư nợ Co-opBank', 'Tổng dư nợ tự cho vay', 'Nợ quá hạn tự cho vay', 'Nợ xấu tự cho vay', 'Tỷ lệ nợ xấu', 'CAR', 'Xếp hạng', 'Trạng thái hoạt động', 'Trạng thái can thiệp', 'Tuân thủ báo cáo', 'Ngày quan sát', 'Số chi nhánh'],
        items.map(item => ({
          values: [branchLabel(item), item.qtdnd_code, item.customer_name, item.customer_code, item.coopbank_outstanding, item.own_total_outstanding, item.own_overdue_amount, item.own_bad_debt_amount, item.own_npl_ratio, item.capital_adequacy_ratio, item.internal_credit_rating, item.operating_status, item.intervention_status, item.reporting_compliance_status, formatDate(item.actual_observation_date), item.branch_count],
          numericColumns: [4, 5, 6, 7, 8, 9, 15],
        })),
        ['TỔNG CỘNG', null, null, null, response.totals.coopbank_outstanding, response.totals.own_total_outstanding, response.totals.own_overdue_amount, response.totals.own_bad_debt_amount, response.totals.own_npl_ratio, null, null, null, null, null, null, null],
        formatMonth(response.period.report_month),
        `Chi nhánh: ${branch ?? 'Tất cả'}; QTDND: ${qtdnd ?? 'Tất cả'}; Trạng thái: ${operatingStatus ?? 'Tất cả'}; Xếp hạng: ${creditRating ?? 'Tất cả'}; Tuân thủ: ${complianceStatus ?? 'Tất cả'}; Tìm kiếm: ${search || 'Không có'}`,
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
      { label: 'Chi nhánh quản lý', align: 'left' as const },
      { label: 'Mã QTDND', align: 'left' as const },
      { label: 'Tên QTDND', align: 'left' as const },
    ];
    const identityRow = (item: BC05Item) => [
      branchLabel(item),
      item.qtdnd_code ?? '—',
      item.customer_name,
    ];
    return [
      {
        title: 'Thông tin nhận diện QTDND',
        columns: [
          ...identity,
          { label: 'Mã khách hàng', align: 'left' as const },
          { label: 'Số chi nhánh', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          item.customer_code,
          String(item.branch_count),
        ]),
      },
      {
        title: 'Dư nợ Co-opBank và danh mục tự cho vay',
        columns: [
          ...identity,
          { label: 'Dư nợ Co-opBank', align: 'right' as const },
          { label: 'Tổng dư nợ tự cho vay', align: 'right' as const },
          { label: 'Nợ quá hạn tự cho vay', align: 'right' as const },
          { label: 'Nợ xấu tự cho vay', align: 'right' as const },
          { label: 'Tỷ lệ nợ xấu', align: 'right' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatDecimal(item.coopbank_outstanding),
          formatDecimal(item.own_total_outstanding),
          formatDecimal(item.own_overdue_amount),
          formatDecimal(item.own_bad_debt_amount),
          formatPercent(item.own_npl_ratio),
        ]),
        totals: [
          'TỔNG CỘNG',
          '',
          '',
          formatDecimal(data.totals.coopbank_outstanding),
          formatDecimal(data.totals.own_total_outstanding),
          formatDecimal(data.totals.own_overdue_amount),
          formatDecimal(data.totals.own_bad_debt_amount),
          formatPercent(data.totals.own_npl_ratio),
        ],
      },
      {
        title: 'CAR, xếp hạng và trạng thái báo cáo',
        columns: [
          ...identity,
          { label: 'CAR', align: 'right' as const },
          { label: 'Xếp hạng', align: 'left' as const },
          { label: 'Trạng thái hoạt động', align: 'left' as const },
          { label: 'Trạng thái can thiệp', align: 'left' as const },
          { label: 'Tuân thủ báo cáo', align: 'left' as const },
          { label: 'Ngày quan sát', align: 'left' as const },
        ],
        rows: data.items.map(item => [
          ...identityRow(item),
          formatPercentagePoints(item.capital_adequacy_ratio),
          item.internal_credit_rating ?? '—',
          item.operating_status ?? '—',
          item.intervention_status ?? '—',
          item.reporting_compliance_status ?? '—',
          formatDate(item.actual_observation_date),
        ]),
      },
    ];
  }, [data]);

  return <div className="report-table-page">
    <Card className="report-filter-card" variant="borderless">
      <div className="report-table-heading">
        <div>
          <Typography.Title level={4}>Báo cáo dạng bảng</Typography.Title>
          <Typography.Text type="secondary">BC05 — Hoạt động QTDND</Typography.Text>
          <ReportTermNote>
            CAR là tỷ lệ an toàn vốn của QTDND. COMPLIANT = tuân thủ đúng hạn; LATE = báo cáo trễ; “—” là chưa có dữ liệu.
          </ReportTermNote>
        </div>
        <Typography.Text type="secondary">Đơn vị: VND</Typography.Text>
      </div>
      <Form layout="vertical" className="report-filter-form">
        <Form.Item label="Tháng báo cáo"><DatePicker picker="month" format="MM/YYYY" value={month} onChange={setMonth} disabledDate={current => !options || current.isBefore(dayjs(options.period.from_month), 'month') || current.isAfter(dayjs(options.period.to_month), 'month')} /></Form.Item>
        <Form.Item label="Chi nhánh quản lý"><Select allowClear value={branchId} onChange={setBranchId} options={options?.branches.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="QTDND"><Select allowClear value={qtdndId} onChange={setQtdndId} options={options?.qtdnds.map(item => ({ value: Number(item.value), label: item.label }))} /></Form.Item>
        <Form.Item label="Trạng thái hoạt động"><Select allowClear value={operatingStatus} onChange={setOperatingStatus} options={options?.operating_statuses} /></Form.Item>
        <Form.Item label="Xếp hạng tín dụng"><Select allowClear value={creditRating} onChange={setCreditRating} options={options?.credit_ratings} /></Form.Item>
        <Form.Item label="Tuân thủ báo cáo"><Select allowClear value={complianceStatus} onChange={setComplianceStatus} options={options?.compliance_statuses} /></Form.Item>
        <Form.Item label="Tìm kiếm"><Input value={search} onChange={event => setSearch(event.target.value)} placeholder="Mã hoặc tên QTDND" allowClear /></Form.Item>
      </Form>
      <Space wrap className="report-table-actions">
        <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch} disabled={!month || !options}>Tra cứu</Button>
        <Button icon={<RedoOutlined />} onClick={handleReset}>Làm mới</Button>
        <Button icon={<DownloadOutlined />} onClick={handleExport} loading={exporting} disabled={!data || !options}>Xuất Excel</Button>
        <PrintReportButton
          disabled={!data}
          reportCode="BC05"
          title="Hoạt động QTDND"
          period={data ? formatMonth(data.period.report_month) : ''}
          unit="VND"
          sections={printSections}
        />
        {data && <Typography.Text type="secondary">Kỳ: {formatMonth(data.period.report_month)}</Typography.Text>}
      </Space>
    </Card>
    {error && <Alert className="report-table-error" type="error" showIcon message={error} />}
    <Card className="report-table-card" variant="borderless">
      <Table<BC05Item>
        rowKey="customer_id"
        columns={columns}
        dataSource={data?.items ?? []}
        loading={loading}
        pagination={pagination}
        onChange={handleTableChange}
        scroll={{ x: 2650, y: 'calc(100vh - 500px)' }}
        sticky
        locale={{ emptyText: <Empty description="Không có dữ liệu BC05" /> }}
        summary={() => data ? <Table.Summary fixed><Table.Summary.Row>
          <Table.Summary.Cell index={0} colSpan={4}>TỔNG CỘNG</Table.Summary.Cell>
          <Table.Summary.Cell index={4} align="right">{formatDecimal(data.totals.coopbank_outstanding)}</Table.Summary.Cell>
          <Table.Summary.Cell index={5} align="right">{formatDecimal(data.totals.own_total_outstanding)}</Table.Summary.Cell>
          <Table.Summary.Cell index={6} align="right">{formatDecimal(data.totals.own_overdue_amount)}</Table.Summary.Cell>
          <Table.Summary.Cell index={7} align="right">{formatDecimal(data.totals.own_bad_debt_amount)}</Table.Summary.Cell>
          <Table.Summary.Cell index={8} align="right">{formatPercent(data.totals.own_npl_ratio)}</Table.Summary.Cell>
          <Table.Summary.Cell index={9} />
          <Table.Summary.Cell index={10} />
          <Table.Summary.Cell index={11} />
          <Table.Summary.Cell index={12} />
          <Table.Summary.Cell index={13} />
          <Table.Summary.Cell index={14} />
          <Table.Summary.Cell index={15} />
        </Table.Summary.Row></Table.Summary> : undefined}
      />
    </Card>
  </div>;
}
