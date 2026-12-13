import { strToU8, zipSync } from 'fflate';
import type {
  BC01Item,
  BC01Period,
  BC01Totals,
} from '../types/reporting';

interface ExportFilters {
  branch?: string;
  customerType?: string;
  product?: string;
  search?: string;
}

const HEADERS = [
  'Chi nhánh',
  'Mã khách hàng',
  'Tên khách hàng',
  'Loại khách hàng',
  'Số hợp đồng tín dụng',
  'Số giấy nhận nợ',
  'Sản phẩm tín dụng',
  'Dư nợ đầu kỳ',
  'Giải ngân trong kỳ',
  'Thu nợ gốc trong kỳ',
  'Dư nợ cuối kỳ',
  'Biến động dư nợ',
];

function escapeXml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&apos;');
}

function columnName(index: number): string {
  let value = index;
  let name = '';
  while (value > 0) {
    const remainder = (value - 1) % 26;
    name = String.fromCharCode(65 + remainder) + name;
    value = Math.floor((value - 1) / 26);
  }
  return name;
}

function stringCell(row: number, column: number, value: string, style = 0): string {
  return `<c r="${columnName(column)}${row}" s="${style}" t="inlineStr"><is><t>${escapeXml(value)}</t></is></c>`;
}

function numberCell(row: number, column: number, value: string, style = 3): string {
  return `<c r="${columnName(column)}${row}" s="${style}" t="n"><v>${value}</v></c>`;
}

function formatMonth(value: string): string {
  const [year, month] = value.split('-');
  return `${month}/${year}`;
}

function formatCustomerType(value: string): string {
  if (value === 'INDIVIDUAL') return 'Cá nhân';
  if (value === 'CORPORATE') return 'Doanh nghiệp';
  if (value === 'QTDND') return 'QTDND';
  return value;
}

function buildSheet(
  items: BC01Item[],
  totals: BC01Totals,
  period: BC01Period,
  filters: ExportFilters,
): string {
  const rows: string[] = [];
  const addRow = (rowNumber: number, cells: string[]) => {
    rows.push(`<row r="${rowNumber}">${cells.join('')}</row>`);
  };

  addRow(1, [stringCell(1, 1, 'BC01 - Quy mô và biến động dư nợ', 1)]);
  addRow(2, [stringCell(2, 1, `Kỳ báo cáo: ${formatMonth(period.from_month)} - ${formatMonth(period.to_month)}`)]);
  addRow(3, [stringCell(3, 1, `Bộ lọc: Chi nhánh: ${filters.branch ?? 'Tất cả'}; Loại khách hàng: ${filters.customerType ?? 'Tất cả'}; Sản phẩm: ${filters.product ?? 'Tất cả'}; Tìm kiếm: ${filters.search ?? 'Không có'}`)]);
  addRow(4, [stringCell(4, 1, 'Đơn vị: VND')]);
  addRow(6, HEADERS.map((header, index) => stringCell(6, index + 1, header, 1)));

  items.forEach((item, itemIndex) => {
    const rowNumber = itemIndex + 7;
    addRow(rowNumber, [
      stringCell(rowNumber, 1, item.branch_name),
      stringCell(rowNumber, 2, item.customer_code),
      stringCell(rowNumber, 3, item.customer_name),
      stringCell(rowNumber, 4, formatCustomerType(item.customer_type)),
      stringCell(rowNumber, 5, item.contract_no),
      stringCell(rowNumber, 6, item.debt_note_no),
      stringCell(rowNumber, 7, item.product_name),
      numberCell(rowNumber, 8, item.opening_balance),
      numberCell(rowNumber, 9, item.disbursement_amount),
      numberCell(rowNumber, 10, item.principal_collected),
      numberCell(rowNumber, 11, item.ending_balance),
      numberCell(rowNumber, 12, item.balance_change),
    ]);
  });

  const totalRow = items.length + 7;
  addRow(totalRow, [
    stringCell(totalRow, 1, 'TỔNG CỘNG', 2),
    numberCell(totalRow, 8, totals.opening_balance, 2),
    numberCell(totalRow, 9, totals.disbursement_amount, 2),
    numberCell(totalRow, 10, totals.principal_collected, 2),
    numberCell(totalRow, 11, totals.ending_balance, 2),
    numberCell(totalRow, 12, totals.balance_change, 2),
  ]);

  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <cols>
    <col min="1" max="12" width="22" customWidth="1"/>
  </cols>
  <sheetData>${rows.join('')}</sheetData>
  <autoFilter ref="A6:L${totalRow}"/>
</worksheet>`;
}

export function downloadBC01Excel(
  items: BC01Item[],
  totals: BC01Totals,
  period: BC01Period,
  filters: ExportFilters,
): void {
  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>`;
  const rootRelationships = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`;
  const workbook = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="BC01" sheetId="1" r:id="rId1"/></sheets>
</workbook>`;
  const workbookRelationships = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`;
  const styles = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0"/></numFmts>
  <fonts count="2">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font>
  </fonts>
  <fills count="3">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF245C88"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="4">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="center"/></xf>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
  </cellXfs>
</styleSheet>`;

  const archive = zipSync({
    '[Content_Types].xml': strToU8(contentTypes),
    '_rels/.rels': strToU8(rootRelationships),
    'xl/workbook.xml': strToU8(workbook),
    'xl/_rels/workbook.xml.rels': strToU8(workbookRelationships),
    'xl/styles.xml': strToU8(styles),
    'xl/worksheets/sheet1.xml': strToU8(buildSheet(items, totals, period, filters)),
  }, { level: 6 });

  const archiveCopy = Uint8Array.from(archive);
  const blob = new Blob([archiveCopy.buffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `BC01_${period.from_month}_${period.to_month}.xlsx`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export interface ExcelRow {
  values: (string | number | null)[];
  numericColumns?: number[];
}

export function downloadReportExcel(
  reportCode: string,
  title: string,
  headers: string[],
  rows: ExcelRow[],
  totals: (string | number | null)[],
  periodLabel: string,
  filtersLabel: string,
  unit: string,
): void {
  const sheetRows: string[] = [];
  const addRow = (rowNumber: number, cells: string[]) => {
    sheetRows.push(`<row r="${rowNumber}">${cells.join('')}</row>`);
  };
  addRow(1, [stringCell(1, 1, `${reportCode} - ${title}`, 1)]);
  addRow(2, [stringCell(2, 1, `Kỳ báo cáo: ${periodLabel}`)]);
  addRow(3, [stringCell(3, 1, `Bộ lọc: ${filtersLabel}`)]);
  addRow(4, [stringCell(4, 1, `Đơn vị: ${unit}`)]);
  addRow(6, headers.map((header, index) => stringCell(6, index + 1, header, 1)));
  rows.forEach((row, rowIndex) => {
    const rowNumber = rowIndex + 7;
    const numericColumns = new Set(row.numericColumns ?? []);
    addRow(rowNumber, row.values.map((value, index) => {
      const text = value === null ? '' : String(value);
      return numericColumns.has(index)
        ? numberCell(rowNumber, index + 1, text)
        : stringCell(rowNumber, index + 1, text);
    }));
  });
  const totalRow = rows.length + 7;
  addRow(totalRow, totals.map((value, index) => {
    const text = value === null ? '' : String(value);
    return index === 0
      ? stringCell(totalRow, 1, text, 2)
      : numberCell(totalRow, index + 1, text, 2);
  }));
  const lastColumn = columnName(headers.length);
  const sheet = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <cols><col min="1" max="${headers.length}" width="22" customWidth="1"/></cols>
  <sheetData>${sheetRows.join('')}</sheetData>
  <autoFilter ref="A6:${lastColumn}${totalRow}"/>
</worksheet>`;
  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>`;
  const rootRelationships = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`;
  const workbook = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="${reportCode}" sheetId="1" r:id="rId1"/></sheets>
</workbook>`;
  const workbookRelationships = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`;
  const styles = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0"/></numFmts>
  <fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>
  <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF245C88"/><bgColor indexed="64"/></patternFill></fill></fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="center"/></xf><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
</styleSheet>`;
  const archive = zipSync({
    '[Content_Types].xml': strToU8(contentTypes),
    '_rels/.rels': strToU8(rootRelationships),
    'xl/workbook.xml': strToU8(workbook),
    'xl/_rels/workbook.xml.rels': strToU8(workbookRelationships),
    'xl/styles.xml': strToU8(styles),
    'xl/worksheets/sheet1.xml': strToU8(sheet),
  }, { level: 6 });
  const blob = new Blob([Uint8Array.from(archive).buffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `${reportCode}_${periodLabel.replaceAll('/', '-')}.xlsx`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
