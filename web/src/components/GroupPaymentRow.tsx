// One inline payment form targets one payee + selected method, never other groups (D22).
import { useId, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, Payee, PayGroupInput, PaymentMethodTotal, SheetStatus } from "../api/client";
import { methodLabel, payeeLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import { formatIls } from "../lib/format";

export interface PaymentContext {
  employeeId: string;
  sheetId: string;
  status: SheetStatus;
}

export function GroupPaymentRow({ payee, method, context }: {
  payee: Payee;
  method: PaymentMethodTotal;
  context?: PaymentContext;
}) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const editable = context && context.status !== "closed";
  const methodName = method.payment_method ? methodLabel(method.payment_method, t) : t("notSelected");
  return (
    <>
      <tr className="payee-method">
        <th scope="row">
          {methodName}
        </th>
        <td className="num">{formatIls(method.to_pay)}</td>
        <td className="num">{formatIls(method.paid)}</td>
        <td className="num">{formatIls(method.remaining)}</td>
        {editable && (
          <td>
            {method.payment_method ? (
              <button type="button" onClick={() => setEditing(true)} disabled={editing}
                aria-label={t("payBy", { payee: payeeLabel(payee, t), method: methodName })}
                aria-expanded={editing}>
                {t("payNow")}
              </button>
            ) : <span className="subtle">{t("selectMethodFirst")}</span>}
          </td>
        )}
      </tr>
      {editable && editing && (
        <tr className="group-payment-row">
          <td colSpan={5}>
            <GroupPaymentForm payee={payee} method={method} context={context}
              onCancel={() => setEditing(false)} />
          </td>
        </tr>
      )}
    </>
  );
}

export function GroupPaymentForm({ payee, method, context, onCancel }: {
  payee: Payee;
  method: PaymentMethodTotal;
  context: PaymentContext;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  const fieldId = useId();
  const queryClient = useQueryClient();
  const [reference, setReference] = useState("");
  const [cashDate, setCashDate] = useState("");
  const isCash = method.payment_method === "cash";
  const payment = useMutation({
    mutationFn: (body: PayGroupInput) => api.payGroup(context.employeeId, context.sheetId, body),
    onSuccess: async () => {
      setReference("");
      setCashDate("");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["sheet", context.employeeId, context.sheetId] }),
        queryClient.invalidateQueries({ queryKey: ["employee", context.employeeId] }),
      ]);
    },
  });
  return (
    <form className="group-payment-form" aria-label={t("payBy", {
      payee: payeeLabel(payee, t),
      method: method.payment_method ? methodLabel(method.payment_method, t) : t("notSelected"),
    })} onSubmit={(event) => {
      event.preventDefault();
      if (reference.trim() && method.payment_method && (!isCash || cashDate) && !payment.isPending) {
        payment.mutate({ payee, payment_method: method.payment_method, reference: reference.trim(),
          ...(isCash ? { cash_payment_date: cashDate } : {}) });
      }
    }}>
      <p className="subtle">{t("groupNote")}</p>
      <div className="inline-edit">
        <label htmlFor={`${fieldId}-reference`}>
          {t("reference")}
          <input id={`${fieldId}-reference`} value={reference} required autoFocus
            disabled={payment.isPending} onChange={(event) => setReference(event.target.value)} />
        </label>
        {isCash && <label htmlFor={`${fieldId}-cash-date`}>
          {t("cashPaymentDate")}
          <input id={`${fieldId}-cash-date`} type="date" value={cashDate} required
            disabled={payment.isPending} onChange={(event) => setCashDate(event.target.value)} />
        </label>}
        <button type="submit" disabled={!reference.trim() || (isCash && !cashDate) || payment.isPending}>
          {payment.isPending ? t("saving") : t("confirmPayment")}
        </button>
        <button type="button" className="link" disabled={payment.isPending} onClick={onCancel}>
          {payment.isSuccess ? t("close") : t("cancel")}
        </button>
      </div>
      {payment.isError && <p className="error" role="alert">{payment.error.message}</p>}
      {payment.isSuccess && <p role="status">
        {payment.data.updated_count === 0 ? t("noUnpaidDemands")
          : payment.data.updated_count === 1 ? t("markedDemandOne")
          : t("markedDemands", { count: payment.data.updated_count })}
      </p>}
    </form>
  );
}
