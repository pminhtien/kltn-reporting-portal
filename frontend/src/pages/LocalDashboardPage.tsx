import { useEffect, useRef, useState } from 'react';
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  Tooltip,
} from 'chart.js';
import { Alert, Card, Empty, Tabs, Typography } from 'antd';
import {
  readLocalReportData,
  type LocalReportData,
  type ReportDataset,
  type ReportKey,
} from '../services/reportData';

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend);

const REPORTS: { key: ReportKey; label: string }[] = [
  { key: 'BC01', label: 'BC01: Dư nợ và biến động tín dụng' },
  { key: 'BC02', label: 'BC02: Chất lượng tín dụng' },
  { key: 'BC03', label: 'BC03: Nghĩa vụ trả nợ và cơ cấu' },
  { key: 'BC04', label: 'BC04: Tài sản bảo đảm và kiểm tra sau giải ngân' },
  { key: 'BC05', label: 'BC05: Hoạt động QTDND' },
];

function ReportChart({ dataset }: { dataset: ReportDataset }) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!canvas.current) return;
    const chart = new Chart(canvas.current, {
      type: 'bar',
      data: {
        labels: dataset.labels,
        datasets: [{
          label: dataset.unit ?? 'Giá trị',
          data: dataset.values,
          backgroundColor: '#245c88',
          borderColor: '#245c88',
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } },
      },
    });
    return () => chart.destroy();
  }, [dataset]);

  return <div className="report-chart"><canvas ref={canvas} /></div>;
}

export default function LocalDashboardPage() {
  const [data, setData] = useState<LocalReportData | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    readLocalReportData(controller.signal)
      .then(setData)
      .catch(cause => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error && cause.message === 'LOCAL_DATA_NOT_CONFIGURED'
            ? 'Chưa cấu hình dữ liệu báo cáo cục bộ.'
            : 'Không thể đọc dữ liệu báo cáo cục bộ.');
        }
      });
    return () => controller.abort();
  }, []);

  const items = REPORTS.map(report => {
    const dataset = data?.reports[report.key];
    return {
      key: report.key,
      label: report.label,
      children: dataset
        ? <Card variant="borderless">
            <Typography.Text type="secondary">{dataset.unit ?? 'Giá trị'}</Typography.Text>
            <ReportChart dataset={dataset} />
          </Card>
        : <Card variant="borderless">
            <Empty description="Chưa cấu hình dữ liệu cho báo cáo này" />
          </Card>,
    };
  });

  return <section className="local-dashboard">
    <Typography.Title level={3}>Dashboard báo cáo trực tiếp</Typography.Title>
    {error && <Alert type="warning" showIcon message={error} />}
    <Tabs items={items} />
  </section>;
}
