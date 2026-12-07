// Payee totals and selected payment methods (to pay / paid / remaining).
// See docs/05-payment-sheet.md section 3. The employee total is net of the insurance deduction.
import { PayeeTotal } from "../api/client";
import { payeeLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import { formatIls } from "../lib/format";
import { GroupPaymentRow, PaymentContext } from "./GroupPaymentRow";

function sumMoney(amounts: string[]): string {
  const cents = amounts.reduce((total, amount) => {
    const negative = amount.startsWith("-");
    const [whole, frac = ""] = amount.replace("-", "").split(".");
    const value = Number(whole || "0") * 100 + Number((frac + "00").slice(0, 2));
    return total + (negative ? -value : value);
  }, 0);
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(cents);
  return `${sign}${Math.trunc(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}

export function PayeeTotalsPanel({ totals, paymentContext }: {
  totals: PayeeTotal[];
  paymentContext?: PaymentContext;
}) {
  const { t } = useI18n();
  const editable = paymentContext && paymentContext.status !== "closed";
  const totalToPay = sumMoney(totals.map((total) => total.to_pay));
  const totalPaid = sumMoney(totals.map((total) => total.paid));
  const totalRemaining = sumMoney(totals.map((total) => total.remaining));
  return (
    <section className="card">
      <h2>{t("totalsByPayee")}</h2>
      <table className="data-table payee-totals">
        <thead>
          <tr>
            <th>{t("payeeMethod")}</th>
            <th className="num">{t("toPay")}</th>
            <th className="num">{t("paid")}</th>
            <th className="num">{t("remaining")}</th>
            {editable && <th>{t("payment")}</th>}
          </tr>
        </thead>
        {totals.map((row) => (
          <tbody key={row.payee}>
            <tr className="payee-summary">
              <th scope="row">{payeeLabel(row.payee, t)}</th>
              <td className="num">{formatIls(row.to_pay)}</td>
              <td className="num">{formatIls(row.paid)}</td>
              <td className="num">{formatIls(row.remaining)}</td>
              {editable && <td></td>}
            </tr>
            {row.by_method?.map((method) => (
              <GroupPaymentRow key={`${paymentContext?.sheetId}:${row.payee}:${method.payment_method}`}
                payee={row.payee} method={method} context={paymentContext} />
            ))}
            {row.advance_adjustment && row.advance_adjustment !== "0.00" && (
              <tr className="payee-deduction">
                <th scope="row">
                  {t("advancesPaid")}
                  <span className="subtle deduction-note">{t("paidTowardSalary")}</span>
                </th>
                <td className="num">{formatIls(row.advance_adjustment)}</td>
                <td className="num">{formatIls("0.00")}</td>
                <td className="num">{formatIls(row.advance_adjustment)}</td>
                {editable && <td></td>}
              </tr>
            )}
            {row.deduction_adjustment && row.deduction_adjustment !== "0.00" && (
              <tr className="payee-deduction">
                <th scope="row">
                  {t("employeeDeductions")}
                  <span className="subtle deduction-note">{t("adjustmentNet")}</span>
                </th>
                <td className="num">{formatIls(row.deduction_adjustment)}</td>
                <td className="num">{formatIls("0.00")}</td>
                <td className="num">{formatIls(row.deduction_adjustment)}</td>
                {editable && <td></td>}
              </tr>
            )}
          </tbody>
        ))}
        <tfoot>
          <tr className="payee-total">
            <th scope="row">{t("total")}</th>
            <td className="num">{formatIls(totalToPay)}</td>
            <td className="num">{formatIls(totalPaid)}</td>
            <td className="num">{formatIls(totalRemaining)}</td>
            {editable && <td></td>}
          </tr>
        </tfoot>
      </table>
    </section>
  );
}
