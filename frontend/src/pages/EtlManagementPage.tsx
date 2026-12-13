import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Descriptions,
  Form,
  Modal,
  Row,
  Select,
  Space,
  Statistic,
  Steps,
  Table,
  Tag,
  Typography,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import dayjs, { type Dayjs } from 'dayjs';
import {
  EtlApiError,
  readEtlOverview,
  readEtlRun,
  readEtlRuns,
  readEtlValidation,
  runEtl,
  validateEtl,
} from '../services/etlApi';
import type {
  EtlOverview,
  EtlRunDetail,
  EtlRunRequest,
  EtlRunStatus,
  EtlRunSummary,
  EtlRunValidationItem,
  EtlRunType,
  EtlValidateResponse,
} from '../types/etl';

const { Title, Text } = Typography;

interface FormValues {
  run_type: EtlRunType;
  from_month?: Dayjs;
  to_month?: Dayjs;
  month?: Dayjs;
}

function statusColor(status: string): string {
  if (status === 'SUCCESS' || status === 'PASSED') return 'green';
  if (status === 'FAILED') return 'red';
  if (status === 'WARNING') return 'orange';
  if (status === 'RUNNING' || status === 'PENDING') return 'blue';
  return 'default';
}

const runStatusLabels: Record<EtlRunStatus, string> = {
  PENDING: 'Đang chờ',
  RUNNING: 'Đang chạy',
  SUCCESS: 'Thành công',
  FAILED: 'Thất bại',
};

const qualityStatusLabels: Record<string, string> = {
  NOT_CHECKED: 'Chưa kiểm tra',
  PASSED: 'Đạt',
  WARNING: 'Cần lưu ý',
  FAILED: 'Không đạt',
};

const runTypeLabels: Record<EtlRunType, string> = {
  ALL_DATA: 'Nạp toàn bộ dữ liệu',
  MONTH_RANGE: 'Nạp theo khoảng tháng',
  SINGLE_MONTH: 'Nạp lại một tháng',
};

function requestFromForm(values: FormValues): EtlRunRequest {
  const payload: EtlRunRequest = { run_type: values.run_type };
  if (values.from_month) payload.from_month = values.from_month.format('YYYY-MM-DD');
  if (values.to_month) payload.to_month = values.to_month.format('YYYY-MM-DD');
  if (values.month) payload.month = values.month.format('YYYY-MM-DD');
  return payload;
}

function remediationForError(code: string): string {
  if (code === 'ETL_DB_CONFIGURATION_INVALID') {
    return 'Cập nhật backend/.env: ETL_DB_HOST, ETL_DB_PORT, ETL_DB_NAME=kltn_sim, ETL_DB_USER=kltn_etl_executor và ETL_DB_PASSWORD bằng mật khẩu do DBA cấp; sau đó khởi động lại backend.';
  }

  if (code === 'ETL_CONNECTION_ERROR' || code === 'ETL_DB_CONNECTION_ERROR') {
    return 'Kiểm tra PostgreSQL local đang chạy, role kltn_etl_executor tồn tại và mật khẩu/host/port trong backend/.env chính xác.';
  }
  if (code === 'ETL_HISTORY_MISSING') {
    return 'Chạy thủ công docs/ETL_MVP_DATABASE.sql trên database kltn_sim để tạo bảng nhật ký ETL và cấp quyền.';
  }
  return 'Kiểm tra backend/.env, PostgreSQL local và docs/ETL_MVP_DATABASE.sql; xem chi tiết lỗi trong API ETL.';
}

function missingConditionLabel(code: string): string {
  const labels: Record<string, string> = {
    ETL_METADATA_UNAVAILABLE: 'Không thể truy vấn metadata ETL.',
    WRONG_DATABASE: 'Database kết nối không phải kltn_sim.',
    DATABASE_READ_ONLY: 'Kết nối ETL đang ở chế độ chỉ đọc.',
    ETL_HISTORY_MISSING: 'Thiếu bảng etl.etl_run hoặc etl.etl_run_validation.',
    ETL_HISTORY_UNAVAILABLE: 'Không thể truy vấn lịch sử ETL.',
    ETL_OBJECTS_MISSING: 'Thiếu bảng, procedure hoặc sequence ETL.',
    ETL_OBJECTS_UNAVAILABLE: 'Không thể truy vấn object ETL.',
  };
  return labels[code] ?? code;
}

function errorDetails(error: unknown): { code: string; message: string } {
  if (error instanceof EtlApiError) {
    return { code: error.code, message: error.message };
  }
  return {
    code: 'UNKNOWN_ERROR',
    message: error instanceof Error ? error.message : 'Không thể tải dữ liệu ETL.',
  };
}

export default function EtlManagementPage() {
  const [form] = Form.useForm<FormValues>();
  const [overview, setOverview] = useState<EtlOverview | null>(null);
  const [runs, setRuns] = useState<EtlRunSummary[]>([]);
  const [validation, setValidation] = useState<EtlValidateResponse | null>(null);
  const [selectedRun, setSelectedRun] = useState<EtlRunDetail | null>(null);
  const [selectedChecks, setSelectedChecks] = useState<EtlRunValidationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<{
    code: string;
    message: string;
  } | null>(null);
  const [historyError, setHistoryError] = useState<{
    code: string;
    message: string;
  } | null>(null);
  const [validating, setValidating] = useState(false);
  const [running, setRunning] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState<EtlRunStatus | undefined>();
  const runningRef = useRef(false);

  const refreshRuns = useCallback(async (
    targetPage = 1,
    filter: EtlRunStatus | undefined = statusFilter,
  ) => {
    try {
      const data = await readEtlRuns(targetPage, 20, filter);
      setRuns(data.items);
      setTotal(data.total);
      setPage(data.page);
      setHistoryError(null);
    } catch (error) {
      setHistoryError(errorDetails(error));
      throw error;
    }
  }, [statusFilter]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setOverviewError(null);
    setHistoryError(null);
    try {
      const [overviewResult, runsResult] = await Promise.allSettled([
        readEtlOverview(),
        refreshRuns(1, statusFilter),
      ]);
      if (overviewResult.status === 'fulfilled') {
        setOverview(overviewResult.value);
        form.setFieldsValue({
          from_month: dayjs(overviewResult.value.default_from_month),
          to_month: dayjs(overviewResult.value.default_to_month),
        });
      } else {
        setOverview(null);
        setOverviewError(errorDetails(overviewResult.reason));
      }
      if (runsResult.status === 'rejected') {
        setHistoryError(errorDetails(runsResult.reason));
      }
    } finally {
      setLoading(false);
    }
  }, [form, refreshRuns, statusFilter]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const handleValidate = async () => {
    try {
      const values = await form.validateFields();
      setValidating(true);
      const result = await validateEtl(requestFromForm(values));
      setValidation(result);
      if (!result.valid) void message.warning('Có điều kiện chưa đạt.');
    } catch (error) {
      const text = error instanceof Error ? error.message : 'Không thể kiểm tra điều kiện.';
      void message.error(text);
    } finally {
      setValidating(false);
    }
  };

  const handleRun = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    try {
      const values = await form.validateFields();
      setRunning(true);
      setConfirmOpen(false);
      const result = await runEtl(requestFromForm(values));
      setSelectedRun(result);
      const quality = await readEtlValidation(result.run_id);
      setSelectedChecks(quality.items);
      await refresh();
      if (result.status === 'SUCCESS') {
        void message.success(
          quality.quality_status === 'PASSED'
            ? 'ETL hoàn thành và dữ liệu đạt kiểm tra chất lượng.'
            : 'ETL hoàn thành; xem kết quả chất lượng.',
        );
      } else {
        void message.error(result.error_message ?? 'ETL thất bại.');
      }
    } catch (error) {
      const text = error instanceof Error ? error.message : 'Không thể chạy ETL.';
      void message.error(text);
    } finally {
      runningRef.current = false;
      setRunning(false);
    }
  };

  const showDetail = async (run: EtlRunSummary) => {
    try {
      const [detail, quality] = await Promise.all([
        readEtlRun(run.run_id),
        readEtlValidation(run.run_id),
      ]);
      setSelectedRun(detail);
      setSelectedChecks(quality.items);
    } catch (error) {
      const text = error instanceof Error ? error.message : 'Không thể tải chi tiết.';
      void message.error(text);
    }
  };

  const columns: ColumnsType<EtlRunSummary> = [
    { title: 'Mã phiên', dataIndex: 'run_id', render: value => <Text code>{String(value).slice(0, 8)}</Text> },
    { title: 'Người thực hiện', dataIndex: 'actor_id' },
    { title: 'Loại', dataIndex: 'run_type', render: value => runTypeLabels[value as EtlRunType] },
    { title: 'Kỳ', render: (_, row) => `${row.first_month_end} → ${row.last_month_end}` },
    { title: 'Trạng thái', dataIndex: 'status', render: value => <Tag color={statusColor(String(value))}>{runStatusLabels[value as EtlRunStatus]}</Tag> },
    { title: 'Chất lượng', dataIndex: 'quality_status', render: value => <Tag color={statusColor(String(value))}>{qualityStatusLabels[String(value)]}</Tag> },
    { title: 'Chi tiết', render: (_, row) => <Button size="small" onClick={() => void showDetail(row)}>Xem</Button> },
  ];

  const runType = Form.useWatch('run_type', form);
  const canRun = validation?.valid === true;

  return <div className="overview">
    <div className="page-heading">
      <div>
        <Text className="eyebrow">QUẢN TRỊ DỮ LIỆU / ETL</Text>
        <Title level={2}>Quản lý ETL</Title>
        <Text type="secondary">Nạp dữ liệu từ OLTP vào Data Mart bằng Stored Procedure.</Text>
      </div>
    </div>

    {overviewError && <Alert
      type="error"
      showIcon
      message={`Không thể tải tổng quan ETL (${overviewError.code})`}
      description={<>
        <div>{overviewError.message}</div>
        <Text strong>Khắc phục:</Text> {remediationForError(overviewError.code)}
      </>}
      className="section-gap"
    />}

    {overview?.missing_conditions.length ? <Alert
      type="warning"
      showIcon
      message="Còn điều kiện chưa sẵn sàng"
      description={<>
        <div>{overview.missing_conditions.map(missingConditionLabel).join(' • ')}</div>
        <Text strong>Khắc phục:</Text>{' '}
        {remediationForError(overview.missing_conditions[0])}
      </>}
      className="section-gap"
    /> : null}

    <Row gutter={[16, 16]}>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Bảng OLTP" value={overview ? overview.oltp_table_count : '—'} loading={loading} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Bảng Dimension" value={overview ? overview.dimension_table_count : '—'} loading={loading} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Bảng Fact" value={overview ? overview.fact_table_count : '—'} loading={loading} /></Card></Col>
      <Col xs={24} sm={12} lg={6}><Card><Statistic title="Stored Procedure" value={overview ? overview.procedure_count : '—'} loading={loading} /></Card></Col>
    </Row>

    <Card title="Tổng quan dữ liệu" bordered={false} className="section-gap">
      <Descriptions column={{ xs: 1, sm: 2, lg: 3 }} size="small">
        <Descriptions.Item label="Database">{overview ? overview.database.name ?? 'Chưa xác minh' : 'Chưa tải được'}</Descriptions.Item>
        <Descriptions.Item label="Chế độ ghi">{overview
          ? overview.database.read_only === false
            ? 'Cho phép ghi'
            : overview.database.read_only === true
              ? 'Chỉ đọc'
              : 'Chưa xác minh'
          : 'Chưa tải được'}</Descriptions.Item>
        <Descriptions.Item label="Phạm vi dữ liệu">{overview
          ? overview.data_from_month && overview.data_to_month
            ? `${overview.data_from_month} → ${overview.data_to_month}`
            : 'Chưa có dữ liệu'
          : 'Chưa tải được'}</Descriptions.Item>
        <Descriptions.Item label="Kỳ Data Mart gần nhất">{overview ? overview.latest_period ?? 'Chưa có dữ liệu' : 'Chưa tải được'}</Descriptions.Item>
        <Descriptions.Item label="Phiên ETL gần nhất">{overview ? overview.latest_run?.run_id.slice(0, 8) ?? 'Chưa có phiên' : 'Chưa tải được'}</Descriptions.Item>
        <Descriptions.Item label="Trạng thái phiên">{overview ? overview.latest_run?.status ?? 'Chưa có phiên' : 'Chưa tải được'}</Descriptions.Item>
      </Descriptions>
    </Card>

    <Card title="Luồng dữ liệu" bordered={false} className="section-gap">
      <Steps
        current={2}
        items={[
          { title: 'OLTP', description: 'Dữ liệu nguồn mô phỏng' },
          { title: 'ETL', description: 'Stored Procedure load_all_months' },
          { title: 'Data Mart', description: 'Dimension và Fact đã nạp' },
        ]}
      />
    </Card>

    <Card title="Cấu hình thực thi" bordered={false} className="section-gap">
      <Form<FormValues>
        form={form}
        layout="vertical"
        initialValues={{
          run_type: 'ALL_DATA',
          from_month: overview ? dayjs(overview.default_from_month) : undefined,
          to_month: overview ? dayjs(overview.default_to_month) : undefined,
        }}
        onValuesChange={() => setValidation(null)}
      >
        <Form.Item name="run_type" label="Loại nạp" required>
          <Select options={[
            { value: 'ALL_DATA', label: 'Nạp toàn bộ dữ liệu' },
            { value: 'MONTH_RANGE', label: 'Nạp theo khoảng tháng' },
            { value: 'SINGLE_MONTH', label: 'Nạp lại một tháng' },
          ]} />
        </Form.Item>
        {runType === 'MONTH_RANGE' && <Space wrap>
          <Form.Item name="from_month" label="Từ tháng" rules={[{ required: true }]}>
            <DatePicker picker="month" format="MM/YYYY" />
          </Form.Item>
          <Form.Item name="to_month" label="Đến tháng" rules={[{ required: true }]}>
            <DatePicker picker="month" format="MM/YYYY" />
          </Form.Item>
        </Space>}
        {runType === 'SINGLE_MONTH' && <Form.Item name="month" label="Tháng nạp lại" rules={[{ required: true }]}>
          <DatePicker picker="month" format="MM/YYYY" />
        </Form.Item>}
        <Space>
          <Button onClick={() => void handleValidate()} loading={validating}>Kiểm tra điều kiện</Button>
          <Button type="primary" disabled={!canRun || running} loading={running} onClick={() => setConfirmOpen(true)}>Chạy ETL</Button>
        </Space>
      </Form>
      {validation && <div className="section-gap">
        {validation.checks.map(check => <Alert
          key={check.code}
          type={check.status === 'PASSED'
            ? 'success'
            : check.status === 'WARNING' ? 'warning' : 'error'}
          showIcon
          message={check.message}
          description={check.target_object}
          style={{ marginBottom: 8 }}
        />)}
      </div>}
    </Card>

    <Card
      title="Lịch sử thực thi"
      bordered={false}
      className="section-gap"
      extra={<Select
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
          void refreshRuns(1, value).catch(() => undefined);
        }}
      />}
    >
      {historyError && <Alert
        type="error"
        showIcon
        message={`Không thể tải lịch sử ETL (${historyError.code})`}
        description={historyError.message}
        style={{ marginBottom: 16 }}
      />}
      <Table<EtlRunSummary>
        columns={columns}
        dataSource={runs}
        rowKey="run_id"
        loading={loading}
        pagination={{
          current: page,
          pageSize: 20,
          total,
          onChange: value => void refreshRuns(value, statusFilter).catch(() => undefined),
        }}
      />
    </Card>

    <Modal
      open={confirmOpen}
      title="Xác nhận nạp Data Mart"
      onCancel={() => setConfirmOpen(false)}
      onOk={() => void handleRun()}
      confirmLoading={running}
      okText="Xác nhận"
      cancelText="Hủy"
    >
      <Text>Thao tác sẽ ghi Data Mart theo cấu hình đã kiểm tra. Tiếp tục?</Text>
    </Modal>

    <Modal
      open={selectedRun !== null}
      title="Chi tiết phiên ETL"
      onCancel={() => {
        setSelectedRun(null);
        setSelectedChecks([]);
      }}
      footer={null}
      width={760}
    >
      {selectedRun && <>
        <Space wrap>
          <Tag color={statusColor(selectedRun.status)}>{runStatusLabels[selectedRun.status]}</Tag>
          <Tag color={statusColor(selectedRun.quality_status)}>{qualityStatusLabels[selectedRun.quality_status]}</Tag>
        </Space>
        <p><Text strong>Người thực hiện:</Text> {selectedRun.actor_id}</p>
        <p><Text strong>Khoảng kỳ:</Text> {selectedRun.first_month_end} → {selectedRun.last_month_end}</p>
        <p><Text strong>Thông báo:</Text> {selectedRun.error_message ?? 'Không có lỗi'}</p>
        {selectedChecks.map((check, index) => <Alert
          key={`${check.check_code}-${check.target_object}-${check.period_end}-${index}`}
          type={check.status === 'PASSED'
            ? 'success'
            : check.status === 'WARNING' ? 'warning' : 'error'}
          showIcon
          message={`${check.check_code}: ${check.message ?? ''}`}
          description={`${check.target_object} · Kỳ ${check.period_end} · Kỳ vọng ${check.expected_value ?? '—'} · Thực tế ${check.actual_value ?? '—'}`}
          style={{ marginBottom: 8 }}
        />)}
      </>}
    </Modal>
  </div>;
}
