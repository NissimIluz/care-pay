import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { PayeeTotalsPanel } from "./PayeeTotalsPanel";
import { PayeeTotal } from "../api/client";
import { formatIls } from "../lib/format";

const employee: PayeeTotal = {
  payee: "employee", to_pay: "200.00", paid: "100.00", remaining: "100.00",
  deduction_adjustment: "0.00",
  by_method: [
    { payment_method: "bank_transfer", to_pay: "100.00", paid: "0.00", remaining: "100.00" },
    { payment_method: "cash", to_pay: "100.00", paid: "100.00", remaining: "0.00" },
  ],
};

function rows(html: string, className: string): string[] {
  return [...html.matchAll(new RegExp(`<tr class="${className}">(.*?)</tr>`, "g"))]
    .map((match) => match[1]);
}

describe("payee payment-method breakdown", () => {
  it("shows paid cash and unpaid transfer as distinct subrows under the employee", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[employee]} />);
    const methods = rows(html, "payee-method");
    expect(rows(html, "payee-summary")).toHaveLength(1);
    expect(methods).toHaveLength(2);
    expect(methods[0]).toContain("Bank transfer");
    expect(methods[0]).toContain(`<td class="num">${formatIls("0.00")}</td>`);
    expect(methods[1]).toContain("Cash");
    expect(methods[1]).toContain(`<td class="num">${formatIls("100.00")}</td>`);
    expect(methods[1]).toContain(`<td class="num">${formatIls("0.00")}</td>`);
    expect(html).not.toContain("Employee deductions");
    const total = rows(html, "payee-total");
    expect(total).toHaveLength(1);
    expect(total[0]).toContain("Total");
    expect(total[0]).toContain(formatIls("200.00"));
    expect(total[0]).toContain(formatIls("100.00"));
  });

  it("shows employee deductions as a separate adjustment alongside gross method totals", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[{
      ...employee, to_pay: "180.00", remaining: "80.00", deduction_adjustment: "-20.00",
    }]} />);
    const deduction = rows(html, "payee-deduction");
    expect(deduction).toHaveLength(1);
    expect(deduction[0]).toContain("Employee deductions");
    expect(deduction[0]).toContain(formatIls("-20.00"));
    expect(rows(html, "payee-method")).toHaveLength(2);
    const total = rows(html, "payee-total")[0];
    expect(total).toContain(formatIls("180.00"));
    expect(total).not.toContain(formatIls("160.00"));
  });

  it("supports a payee with only one selected method and one with no payments", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[{
      payee: "severance_fund", to_pay: "500.00", paid: "0.00", remaining: "500.00",
      deduction_adjustment: "0.00", by_method: [{
        payment_method: "bank_transfer", to_pay: "500.00", paid: "0.00", remaining: "500.00",
      }],
    }, {
      payee: "insurance_company", to_pay: "0.00", paid: "0.00", remaining: "0.00",
      deduction_adjustment: "0.00", by_method: [],
    }]} />);
    expect(rows(html, "payee-summary")).toHaveLength(2);
    expect(rows(html, "payee-method")).toHaveLength(1);
    expect(html).toContain("Severance account");
    expect(html).not.toContain("Cash");
  });

  it("keeps demands with no selected payment method visible", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[{
      ...employee, by_method: [{
        payment_method: null, to_pay: "200.00", paid: "0.00", remaining: "200.00",
      }],
    }]} />);
    expect(rows(html, "payee-method")[0]).toContain("Not selected");
  });
});
