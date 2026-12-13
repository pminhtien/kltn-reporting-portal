import dayjs from 'dayjs';
import { Button, Typography } from 'antd';
import { PrinterOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';

export function formatDecimal(value: string | null): string {
  if (value === null) return '—';
  const normalized = value.trim();
  const negative = normalized.startsWith('-');
  const unsigned = negative ? normalized.slice(1) : normalized;
  const [whole, fraction] = unsigned.split('.');
  const formatted = new Intl.NumberFormat('vi-VN').format(BigInt(whole || '0'));
  const result = fraction ? `${formatted},${fraction}` : formatted;
  return negative ? `-${result}` : result;
}

export function formatPercent(value: string | null): string {
  if (value === null) return '—';
  const number = Number(value) * 100;
  return `${number.toLocaleString('vi-VN', { maximumFractionDigits: 2 })}%`;
}

export function formatPercentagePoints(value: string | null): string {
  if (value === null) return '—';
  return `${Number(value).toLocaleString('vi-VN', { maximumFractionDigits: 2 })}%`;
}

export function formatCustomerType(value: string): string {
  if (value === 'INDIVIDUAL') return 'Cá nhân';
  if (value === 'CORPORATE') return 'Doanh nghiệp';
  if (value === 'QTDND') return 'QTDND';
  return value;
}

export function formatDate(value: string | null): string {
  return value ? dayjs(value).format('DD/MM/YYYY') : '—';
}

export function formatMonth(value: string): string {
  return dayjs(value).format('MM/YYYY');
}

export function ReportTermNote({ children }: { children: string }) {
  return <Typography.Text
    type="secondary"
    className="report-definition-note"
  >
    {children}
  </Typography.Text>;
}

export interface PrintColumn {
  label: string;
  align?: 'left' | 'right' | 'center';
}

export interface PrintSection {
  title: string;
  columns: PrintColumn[];
  rows: string[][];
  totals?: string[];
}

interface PrintReportButtonProps {
  disabled?: boolean;
  reportCode: string;
  title: string;
  period: string;
  unit: string;
  sections: PrintSection[];
}

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function openPrintReport({
  reportCode,
  title,
  period,
  unit,
  sections,
}: Omit<PrintReportButtonProps, 'disabled'>): void {
  const printWindow = window.open('', '_blank');
  if (!printWindow) return;
  printWindow.opener = null;

  const sectionHtml = sections.map((section, sectionIndex) => {
    const header = section.columns.map(column => (
      `<th style="text-align:${column.align ?? 'left'}">${escapeHtml(column.label)}</th>`
    )).join('');
    const body = section.rows.map(row => `<tr>${section.columns.map((column, index) => (
      `<td style="text-align:${column.align ?? 'left'}">${escapeHtml(row[index] ?? '—')}</td>`
    )).join('')}</tr>`).join('');
    const totals = section.totals
      ? `<tr class="totals">${section.columns.map((column, index) => (
        `<td style="text-align:${column.align ?? 'left'}">${escapeHtml(section.totals?.[index] ?? '')}</td>`
      )).join('')}</tr>`
      : '';
    return `<section class="print-section${sectionIndex > 0 ? ' page-break' : ''}">
      <h2>${escapeHtml(section.title)}</h2>
      <table>
        <thead><tr>${header}</tr></thead>
        <tbody>${body}${totals}</tbody>
      </table>
    </section>`;
  }).join('');

  printWindow.document.write(`<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>${escapeHtml(reportCode)} - ${escapeHtml(title)}</title>
  <style>
    @page { size: A4 landscape; margin: 10mm; }
    * { box-sizing: border-box; }
    body { margin: 0; color: #143b5b; font-family: Arial, sans-serif; font-size: 9px; }
    .report-heading { margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid #b9c9d5; }
    h1 { margin: 0 0 3px; font-size: 16px; }
    .meta { color: #55728b; font-size: 10px; }
    .print-section { margin-top: 10px; }
    .print-section h2 { margin: 0 0 5px; font-size: 11px; }
    .page-break { break-before: page; page-break-before: always; }
    table { width: 100%; border-collapse: collapse; table-layout: fixed; }
    th, td { border: 1px solid #c6d3dc; padding: 4px; vertical-align: top; overflow-wrap: anywhere; }
    th { background: #eaf3f9; font-weight: 700; }
    tr { break-inside: avoid; page-break-inside: avoid; }
    .totals td { background: #eaf3f9; font-weight: 700; }
  </style>
</head>
<body>
  <div class="report-heading">
    <h1>${escapeHtml(reportCode)} - ${escapeHtml(title)}</h1>
    <div class="meta">Kỳ báo cáo: ${escapeHtml(period)} · Đơn vị: ${escapeHtml(unit)}</div>
  </div>
  ${sectionHtml}
</body>
</html>`);
  printWindow.document.close();
  printWindow.focus();
  printWindow.setTimeout(() => printWindow.print(), 150);
}

export function PrintReportButton({
  disabled,
  ...report
}: PrintReportButtonProps) {
  return <Button
    icon={<PrinterOutlined />}
    onClick={() => openPrintReport(report)}
    disabled={disabled}
  >
    Xuất PDF
  </Button>;
}

export function fixedColumn<T>(
  title: string,
  dataIndex: keyof T,
  width: number,
): ColumnsType<T>[number] {
  return {
    title,
    dataIndex: dataIndex as string,
    key: dataIndex as string,
    width,
    fixed: 'left',
    sorter: true,
    ellipsis: true,
  };
}
