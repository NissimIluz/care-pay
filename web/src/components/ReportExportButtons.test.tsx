import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { ReportExportButtons } from "./ReportExportButtons";

describe("monthly report exports", () => {
  it("opens the selected month's employee, internal and payslip report as separate printable documents", () => {
    const html = renderToStaticMarkup(<ReportExportButtons employeeId="worker-id" sheetId="november-sheet"
      period={{ year: 2026, month: 11 }} />);
    expect(html.match(/<a /g)).toHaveLength(3);
    expect(html).toContain('href="/api/employees/worker-id/sheets/november-sheet/reports/employee"');
    expect(html).toContain('href="/api/employees/worker-id/sheets/november-sheet/reports/internal"');
    expect(html).toContain('href="/api/employees/worker-id/sheets/november-sheet/reports/payslip"');
    expect(html).toContain("Export employee report for November 2026");
    expect(html).toContain("Export internal report for November 2026");
    expect(html).toContain("Export like a payslip for November 2026");
    expect(html.match(/target="_blank"/g)).toHaveLength(3);
    expect(html.match(/rel="noopener noreferrer"/g)).toHaveLength(3);
  });

  it("keeps links scoped to each sheet when several months are shown in employee history", () => {
    const html = renderToStaticMarkup(<>
      <ReportExportButtons employeeId="worker" sheetId="october" period={{ year: 2026, month: 10 }} />
      <ReportExportButtons employeeId="worker" sheetId="november" period={{ year: 2026, month: 11 }} />
    </>);
    expect(html).toContain("/sheets/october/reports/employee");
    expect(html).toContain("/sheets/november/reports/employee");
    expect(html).toContain("October 2026");
    expect(html).toContain("November 2026");
  });
});
