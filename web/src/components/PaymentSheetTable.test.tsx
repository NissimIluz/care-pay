import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PaymentSheetTable } from "./PaymentSheetTable";
import { SheetDetail, SheetLine } from "../api/client";
import { paymentLineLabel, selectableLineIds } from "../lib/paymentLines";

function line(overrides: Partial<SheetLine>): SheetLine {
  return {
    id: "food", component_key: "food", name: "Food", payee: "employee",
    is_summary: true, parent_line_id: null, demand_date: null, demand_kind: null,
    unit_rate: "200.00", units: "2", minimum_units: null, calculated_amount: "400.00",
    employee_deduction: "0.00", payment_method: "bank_transfer", payment_status: "unpaid",
    reference: null, cash_payment_date: null, cash_reference: null, paid_at: null,
    blockers: [], allowed_methods: ["bank_transfer", "cash"], ...overrides,
  };
}

const lines = [
  line({}),
  line({ id: "food-1", is_summary: false, parent_line_id: "food", units: "1",
    calculated_amount: "200.00", demand_kind: "weekly", demand_date: "2026-11-23" }),
  line({ id: "food-2", is_summary: false, parent_line_id: "food", units: "1",
    calculated_amount: "200.00", demand_kind: "weekly", demand_date: "2026-11-30" }),
];

function render(status: SheetDetail["status"], rows = lines): string {
  const sheet: SheetDetail = {
    id: "sheet", period: { year: 2026, month: 11 }, status, obligated_days: "8.00",
    days_in_month: 30, overdue: false, lines: rows, shabbat: [], shabbat_billing: null,
    weekly_demands: [{ date: "2026-11-23" }, { date: "2026-11-30" }],
    payee_totals: [], validation: { can_close: false, blockers: [] },
  };
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <PaymentSheetTable employeeId="employee" sheetId="sheet" sheet={sheet} />
    </QueryClientProvider>,
  );
}

describe("independent payment demand controls", () => {
  it("renders a summary and two individually payable dated weeks", () => {
    const html = render("open");
    expect(html).toContain("Pay each demand below");
    expect(html).toContain("Week starting 23.11.2026");
    expect(html).toContain("Week starting 30.11.2026");
    expect(html.match(/>Mark paid</g)).toHaveLength(2);
    expect(html.match(/placeholder="reference \(asmachta\)"/g)).toHaveLength(2);
    expect(html).not.toContain(">Save<");
    expect(html.indexOf("Cash date / reference")).toBeLessThan(html.indexOf(">Paid<"));
    expect(html.indexOf('placeholder="reference (asmachta)"')).toBeLessThan(html.indexOf(">Mark paid<"));
    expect(html.match(/aria-label="Select Food - Week starting/g)).toHaveLength(2);
    expect(html).toContain('aria-label="Select all"');
    expect(html.indexOf('aria-label="Select all"')).toBeLessThan(
      html.indexOf('aria-label="Select Food - Week starting'),
    );
  });

  it("puts the cash date and reference before Mark paid", () => {
    const cash = line({
      id: "cash-week", is_summary: false, parent_line_id: "food", payment_method: "cash",
      demand_kind: "weekly", demand_date: "2026-11-23",
    });
    const html = render("open", [cash]);
    const dateAt = html.indexOf('type="date"');
    const referenceAt = html.indexOf('placeholder="cash reference (optional)"');
    const paidAt = html.indexOf(">Mark paid<");
    expect(dateAt).toBeGreaterThan(-1);
    expect(dateAt).toBeLessThan(referenceAt);
    expect(referenceAt).toBeLessThan(paidAt);
    expect(html).toMatch(/<button disabled="">Mark paid<\/button>/);
    expect(html).not.toContain(">Save<");
  });

  it("keeps the second demand payable when the first is paid", () => {
    const rows = lines.map((row, index) => index === 1
      ? { ...row, payment_status: "paid" as const, reference: "WEEK-ONE" } : row);
    const html = render("open", rows);
    expect(html.match(/>Mark paid</g)).toHaveLength(1);
    expect(html).toContain("WEEK-ONE");
    expect(selectableLineIds(rows)).toEqual(new Set(["food-2"]));
  });

  it("shows no payment actions on closed sheets", () => {
    const html = render("closed");
    expect(html).not.toContain(">Mark paid<");
    expect(html).not.toContain(">Save<");
    expect(html).not.toContain("Mark selected as paid");
    expect(html).not.toContain("Select all");
    expect(html).toContain("disabled");
  });

  it("identifies adjustment blockers distinctly from dated payments", () => {
    const adjustment = line({ name: "Shabbat pay", parent_line_id: "shabbat",
      is_summary: false, demand_kind: "minimum" });
    expect(paymentLineLabel(adjustment)).toBe("Shabbat pay - Contract minimum adjustment");
  });
});
