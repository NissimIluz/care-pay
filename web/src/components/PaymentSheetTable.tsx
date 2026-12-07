// Payment-sheet lines table. See docs/04-screens.md and docs/05-payment-sheet.md.
// Split components retain a summary; dated child demands each have their own payment controls.
// The Shabbat summary expands its selector. Bulk actions target payable demands only (D20).
import { ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  api,
  LineUpdate,
  PaymentMethod,
  SheetDetail,
  SheetLine,
} from "../api/client";
import { ShabbatSelector } from "./ShabbatSelector";
import { blockerLabel, componentName, demandLabel, methodLabel, paymentLineLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import { formatIls } from "../lib/format";
import { selectableLineIds } from "../lib/paymentLines";

export function PaymentSheetTable({
  employeeId,
  sheetId,
  sheet,
}: {
  employeeId: string;
  sheetId: string;
  sheet: SheetDetail;
}) {
  const queryClient = useQueryClient();
  const { t } = useI18n();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const selectAllRef = useRef<HTMLInputElement>(null);
  const drafts = useRef(new Map<string, LineUpdate>());
  const rememberDraft = useCallback((lineId: string, fields: LineUpdate) => {
    drafts.current.set(lineId, fields);
  }, []);
  useEffect(() => {
    const available = selectableLineIds(sheet.lines);
    setSelected((previous) => new Set([...previous].filter((id) => available.has(id))));
  }, [sheet.lines]);

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["sheet", employeeId, sheetId] });

  const editable = sheet.status !== "closed";

  const bulkPay = useMutation({
    mutationFn: async (lineIds: string[]) => {
      const results: { line_id: string; success: boolean; reason?: string }[] = [];
      for (const lineId of lineIds) {
        try {
          await api.updateLine(employeeId, sheetId, lineId, {
            payment_status: "paid",
            ...(drafts.current.get(lineId) ?? {}),
          });
          results.push({ line_id: lineId, success: true });
        } catch (error) {
          results.push({ line_id: lineId, success: false, reason: failureReason(error) });
        }
      }
      return { results };
    },
    onSuccess: (res) => {
      const failed = res.results.filter((r) => !r.success);
      if (failed.length > 0) {
        alert(
          t("someLinesFailed") + "\n" +
            failed
              .map((f) => `- ${lineName(sheet, f.line_id, t)}: ${blockerLabel(f.reason ?? "", t)}`)
              .join("\n"),
        );
      }
      setSelected(new Set());
      invalidate();
    },
  });

  const availableIds = selectableLineIds(sheet.lines);
  const allSelected =
    availableIds.size > 0 && [...availableIds].every((id) => selected.has(id));
  const partiallySelected =
    !allSelected && [...availableIds].some((id) => selected.has(id));
  useEffect(() => {
    if (selectAllRef.current) selectAllRef.current.indeterminate = partiallySelected;
  }, [partiallySelected]);

  const toggleSelect = (id: string, on: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });

  return (
    <section className="card">
      <div className="page-header">
        <h2>{t("lines")}</h2>
        {editable && (
          <button
            onClick={() => bulkPay.mutate([...selected])}
            disabled={selected.size === 0 || bulkPay.isPending}
          >
            {t("markSelected", { count: selected.size })}
          </button>
        )}
      </div>

      <table className="data-table lines">
        <thead>
          <tr>
            <th>
              {editable && availableIds.size > 0 && (
                <label className="checkbox">
                  <input
                    ref={selectAllRef}
                    type="checkbox"
                    aria-label={t("selectAll")}
                    checked={allSelected}
                    disabled={bulkPay.isPending}
                    onChange={(event) =>
                      setSelected(event.target.checked ? new Set(availableIds) : new Set())
                    }
                  />
                  {t("selectAll")}
                </label>
              )}
            </th>
            <th>{t("component")}</th>
            <th className="num">{t("amount")}</th>
            <th>{t("method")}</th>
            <th>{t("cashDateReference")}</th>
            <th>{t("paid")}</th>
          </tr>
        </thead>
        <tbody>
          {sheet.lines.map((line) => (
            <LineRow
              key={line.id}
              line={line}
              employeeId={employeeId}
              sheetId={sheetId}
              editable={editable}
              invalidate={invalidate}
              selected={selected.has(line.id)}
              onSelect={(on) => toggleSelect(line.id, on)}
              onDraft={rememberDraft}
              shabbat={
                line.component_key === "shabbat" && !line.parent_line_id ? (
                  <ShabbatSelector
                    employeeId={employeeId}
                    sheetId={sheetId}
                    shabbat={sheet.shabbat}
                    billing={sheet.shabbat_billing}
                    obligatedDays={sheet.obligated_days}
                    daysInMonth={sheet.days_in_month}
                    editable={sheet.status === "open"}
                  />
                ) : null
              }
            />
          ))}
        </tbody>
      </table>
      {bulkPay.isError && <p className="error">{(bulkPay.error as Error).message}</p>}
    </section>
  );
}

function LineRow({
  line,
  employeeId,
  sheetId,
  editable,
  invalidate,
  selected,
  onSelect,
  onDraft,
  shabbat,
}: {
  line: SheetLine;
  employeeId: string;
  sheetId: string;
  editable: boolean;
  invalidate: () => void;
  selected: boolean;
  onSelect: (on: boolean) => void;
  onDraft: (lineId: string, fields: LineUpdate) => void;
  shabbat: ReactNode;
}) {
  const { t } = useI18n();
  const [reference, setReference] = useState(line.reference ?? "");
  const [cashDate, setCashDate] = useState(line.cash_payment_date ?? "");
  const [cashRef, setCashRef] = useState(line.cash_reference ?? "");

  // Resync local drafts when the server line changes (after a refetch).
  useEffect(() => {
    setReference(line.reference ?? "");
    setCashDate(line.cash_payment_date ?? "");
    setCashRef(line.cash_reference ?? "");
  }, [line.reference, line.cash_payment_date, line.cash_reference]);

  const mutation = useMutation({
    mutationFn: (body: LineUpdate) => api.updateLine(employeeId, sheetId, line.id, body),
    onSuccess: invalidate,
  });

  const isPaid = line.payment_status === "paid";
  const canEditPayment = editable && !isPaid;
  const method = line.payment_method;
  const isCash = method === "cash";
  const paymentFields = paymentDraft(method, reference, cashDate, cashRef);

  useEffect(() => {
    onDraft(line.id, paymentDraft(method, reference, cashDate, cashRef));
  }, [onDraft, line.id, method, reference, cashDate, cashRef]);

  const label = paymentLineLabel(line, t);

  if (line.is_summary) {
    return (
      <>
        <tr className="component-summary">
          <td></td>
          <th scope="row">{componentName(line.component_key, line.name, t)}</th>
          <td className="num">{formatIls(line.calculated_amount)}</td>
          <td colSpan={3} className="subtle">{t("payEachDemand")}</td>
        </tr>
        {shabbat && (
          <tr className="shabbat-row">
            <td></td>
            <td colSpan={5}>{shabbat}</td>
          </tr>
        )}
      </>
    );
  }

  return (
    <>
      <tr className={`${isPaid ? "paid-row" : ""} ${line.parent_line_id ? "demand-row" : ""}`}>
        <td>
          {editable && !isPaid && (
            <input
              type="checkbox"
              aria-label={t("selectLine", { label })}
              checked={selected}
              onChange={(e) => onSelect(e.target.checked)}
            />
          )}
        </td>
        <td>{demandLabel(line, t)}</td>
        <td className="num">{formatIls(line.calculated_amount)}</td>
        <td>
          <select
            aria-label={t("paymentMethodFor", { label })}
            value={method ?? ""}
            disabled={!canEditPayment || mutation.isPending}
            onChange={(e) =>
              mutation.mutate({ payment_method: e.target.value as PaymentMethod })
            }
          >
            {!method && <option value="">{t("selectMethod")}</option>}
            {line.allowed_methods.map((m) => (
              <option key={m} value={m}>
                {methodLabel(m, t)}
              </option>
            ))}
          </select>
        </td>
        <td>
          {isCash ? (
            <span className="inline-edit">
              <input
                type="date"
                aria-label={t("cashDateFor", { label })}
                value={cashDate}
                disabled={!canEditPayment || mutation.isPending}
                onChange={(e) => setCashDate(e.target.value)}
              />
              <input
                placeholder={t("cashReferencePlaceholder")}
                aria-label={t("cashReferenceFor", { label })}
                value={cashRef}
                disabled={!canEditPayment || mutation.isPending}
                onChange={(e) => setCashRef(e.target.value)}
              />
            </span>
          ) : (
            <input
              placeholder={t("referencePlaceholder")}
              aria-label={t("referenceFor", { label })}
              value={reference}
              disabled={!canEditPayment || mutation.isPending}
              onChange={(e) => setReference(e.target.value)}
            />
          )}
        </td>
        <td>
          {isPaid ? (
            <span className="inline-edit">
              <span className="badge status-closed">{t("paid")}</span>
              {editable && (
                <button
                  className="link"
                  disabled={mutation.isPending}
                  onClick={() => mutation.mutate({ payment_status: "unpaid" })}
                >
                  {t("undo")}
                </button>
              )}
            </span>
          ) : (
            editable && (
              <button
                onClick={() => mutation.mutate({ payment_status: "paid", ...paymentFields })}
                disabled={mutation.isPending || !canMarkPaid(method, reference, cashDate)}
              >
                {t("markPaid")}
              </button>
            )
          )}
        </td>
      </tr>
      {line.blockers.length > 0 && line.blockers[0] !== "unpaid" && (
        <tr className="blocker-row">
          <td></td>
          <td colSpan={5} className="error">
            {line.blockers.map((b) => blockerLabel(b, t)).join(", ")}
          </td>
        </tr>
      )}
      {shabbat && (
        <tr className="shabbat-row">
          <td></td>
          <td colSpan={5}>{shabbat}</td>
        </tr>
      )}
      {mutation.isError && (
        <tr>
          <td></td>
          <td colSpan={5} className="error">
            {(mutation.error as Error).message}
          </td>
        </tr>
      )}
    </>
  );
}

function paymentDraft(
  method: PaymentMethod | null,
  reference: string,
  cashDate: string,
  cashRef: string,
): LineUpdate {
  if (method === "cash") {
    return { cash_payment_date: cashDate || null, cash_reference: cashRef.trim() || null };
  }
  return { reference: reference.trim() || null };
}

function canMarkPaid(method: PaymentMethod | null, reference: string, cashDate: string): boolean {
  if (method === "cash") return cashDate !== "";
  if (method === "bank_transfer" || method === "check") return reference.trim() !== "";
  return true;
}

function failureReason(error: unknown): string {
  if (error instanceof ApiError && error.details && typeof error.details === "object") {
    const blockers = (error.details as { blockers?: unknown }).blockers;
    if (Array.isArray(blockers) && typeof blockers[0] === "string") return blockers[0];
  }
  return error instanceof Error ? error.message : "error";
}

function lineName(sheet: SheetDetail, lineId: string, t: ReturnType<typeof useI18n>["t"]): string {
  const line = sheet.lines.find((l) => l.id === lineId);
  return line ? paymentLineLabel(line, t) : lineId;
}
