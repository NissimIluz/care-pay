import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { GroupPaymentForm } from "./GroupPaymentRow";
import { PayeeTotalsPanel } from "./PayeeTotalsPanel";
import { PayeeTotal, PaymentMethod, PaymentMethodTotal } from "../api/client";

function subtotal(method: PaymentMethod | null): PaymentMethodTotal {
  return { payment_method: method, to_pay: "100.00", paid: "0.00", remaining: "100.00" };
}

const employee: PayeeTotal = {
  payee: "employee", to_pay: "180.00", paid: "0.00", remaining: "180.00",
  deduction_adjustment: "-20.00", by_method: [subtotal("bank_transfer"), subtotal("cash")],
};
const context = { employeeId: "employee", sheetId: "sheet", status: "open" as const };

describe("payee/method payment actions", () => {
  it("places separate scoped pay buttons on the payment-method rows", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[employee]} paymentContext={context} />);
    expect(html.match(/>Pay now</g)).toHaveLength(2);
    expect(html).toContain('aria-label="Pay Employee by Bank transfer"');
    expect(html).toContain('aria-label="Pay Employee by Cash"');
    expect(html.match(/aria-expanded="false"/g)).toHaveLength(2);
    expect(html).not.toContain("group-payment-form");
    expect(html).not.toContain("Mark all remaining as paid");
  });

  it("offers no pay buttons for a closed sheet", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[employee]}
      paymentContext={{ ...context, status: "closed" }} />);
    expect(html).not.toContain("Pay now");
    expect(html).not.toContain("group-payment-form");
  });

  it("requires selection of a payment method before a group can be paid", () => {
    const html = renderToStaticMarkup(<PayeeTotalsPanel totals={[{
      ...employee, by_method: [subtotal(null)],
    }]} paymentContext={context} />);
    expect(html).toContain("Select a payment method first");
    expect(html).not.toContain("Pay now");
  });

  it.each(["bank_transfer", "check", "cash"] as const)(
    "requests a reference for %s and a date only for cash", (method) => {
      const html = renderToStaticMarkup(
        <QueryClientProvider client={new QueryClient()}>
          <GroupPaymentForm payee="employee" method={subtotal(method)} context={context}
            onCancel={() => undefined} />
        </QueryClientProvider>,
      );
      expect(html).toContain("Reference");
      expect(html).toContain("required");
      expect(html).toContain("Confirm payment");
      expect(html).toContain("Earlier payments stay unchanged.");
      if (method === "cash") {
        expect(html).toMatch(/type="date"[^>]*required=""/);
      } else {
        expect(html).not.toContain('type="date"');
        expect(html).not.toContain("Cash payment date");
      }
    },
  );
});
