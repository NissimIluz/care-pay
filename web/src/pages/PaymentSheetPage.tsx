// Screen 3: monthly payment sheet. The richest screen. See docs/04-screens.md and
// docs/05-payment-sheet.md. Navigated to by employee GUID + sheet id.
import { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, SheetDetail } from "../api/client";
import { PayeeTotalsPanel } from "../components/PayeeTotalsPanel";
import { ReportExportButtons } from "../components/ReportExportButtons";
import { PaymentSheetTable } from "../components/PaymentSheetTable";
import { AiChat } from "../components/AiChat";
import { blockerLabel, paymentLineLabel, statusLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import { formatPeriod } from "../lib/format";

export function PaymentSheetPage() {
  const { employeeId, sheetId } = useParams<{ employeeId: string; sheetId: string }>();
  const navigate = useNavigate();
  const empId = employeeId!;
  const shId = sheetId!;
  const queryClient = useQueryClient();
  const { locale, t } = useI18n();
  const sheetKey = ["sheet", empId, shId];

  const { data: sheet, isLoading, isError, error } = useQuery({
    queryKey: sheetKey,
    queryFn: () => api.getSheet(empId, shId),
  });

  const [daysDraft, setDaysDraft] = useState<string | null>(null);

  const invalidate = () => queryClient.invalidateQueries({ queryKey: sheetKey });

  const saveDays = useMutation({
    mutationFn: (value: string) => api.updateSheet(empId, shId, value),
    onSuccess: () => {
      setDaysDraft(null);
      invalidate();
    },
  });
  const submit = useMutation({
    mutationFn: () => api.submitSheet(empId, shId),
    onSuccess: invalidate,
  });
  const close = useMutation({
    mutationFn: () => api.closeSheet(empId, shId),
    onSuccess: invalidate,
  });
  const remove = useMutation({
    mutationFn: () => api.deleteSheet(empId, shId),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: sheetKey });
      queryClient.invalidateQueries({ queryKey: ["employee", empId] });
      navigate(`/employees/${empId}`);
    },
  });

  if (isLoading) return <main className="page"><p>{t("loading")}</p></main>;
  if (isError) return <main className="page"><p className="error">{(error as Error).message}</p></main>;
  if (!sheet) return null;

  const isOpen = sheet.status === "open";

  return (
    <main className="page">
      <p>
        <Link className="back-link" to={`/employees/${empId}`}>{t("backToEmployee")}</Link>
      </p>

      <header className="page-header">
        <h1>{t("paymentSheetTitle", { period: formatPeriod(sheet.period.year, sheet.period.month, locale) })}</h1>
        <span className={`badge status-${sheet.status}`}>
          {statusLabel(sheet.status, t)}
        </span>
      </header>

      {sheet.overdue && (
        <div className="banner overdue">
          {t("overdueBanner")}
        </div>
      )}

      {sheet.status !== "closed" && sheet.validation.blockers.length > 0 && (
        <div className="banner warning">
          <strong>{t("cannotClose")}</strong> {t("resolveBefore")}
          <ul>
            {sheet.validation.blockers.map((b, i) => (
              <li key={i}>
                {t("lineBlocker", {
                  name: lineName(sheet, b.line_id, t),
                  reason: blockerLabel(b.reason, t),
                })}
              </li>
            ))}
          </ul>
        </div>
      )}

      <section className="card">
        <h2>{t("obligatedDays")}</h2>
        <p className="subtle">
          {t("obligatedHint")}
        </p>
        <div className="inline-edit">
          {daysDraft === null ? (
            <>
              <span>
                {t("daysOf", { days: sheet.obligated_days, total: sheet.days_in_month })}
              </span>
              {isOpen && (
                <button className="link" onClick={() => setDaysDraft(sheet.obligated_days)}>
                  {t("edit")}
                </button>
              )}
            </>
          ) : (
            <>
              <input value={daysDraft} onChange={(e) => setDaysDraft(e.target.value)} />
              <span>{t("ofTotal", { total: sheet.days_in_month })}</span>
              <button onClick={() => saveDays.mutate(daysDraft)} disabled={saveDays.isPending}>
                {t("save")}
              </button>
              <button className="link" onClick={() => setDaysDraft(null)}>
                {t("cancel")}
              </button>
            </>
          )}
        </div>
        {saveDays.isError && <p className="error">{(saveDays.error as Error).message}</p>}
      </section>

      <ReportExportButtons employeeId={empId} sheetId={shId} period={sheet.period} />

      <PayeeTotalsPanel totals={sheet.payee_totals}
        paymentContext={{ employeeId: empId, sheetId: shId, status: sheet.status }} />

      <PaymentSheetTable employeeId={empId} sheetId={shId} sheet={sheet} />

      <section className="card">
        <h2>{t("lifecycle")}</h2>
        <div className="inline-edit">
          {isOpen && (
            <>
              <button
                onClick={() => {
                  if (confirm(t("submitConfirm"))) submit.mutate();
                }}
                disabled={submit.isPending}
              >
                {t("submitForApproval")}
              </button>
              <button
                className="danger"
                onClick={() => {
                  if (confirm(t("deleteSheetConfirm"))) {
                    remove.mutate();
                  }
                }}
                disabled={remove.isPending}
              >
                {t("deleteSheet")}
              </button>
            </>
          )}
          {sheet.status === "pending_approval" && (
            <button
              onClick={() => {
                if (confirm(t("closeConfirm"))) close.mutate();
              }}
              disabled={!sheet.validation.can_close || close.isPending}
            >
              {t("closeSheet")}
            </button>
          )}
          {sheet.status === "closed" && <span className="subtle">{t("closedReadonly")}</span>}
        </div>
        {submit.isError && <p className="error">{(submit.error as Error).message}</p>}
        {close.isError && <p className="error">{(close.error as Error).message}</p>}
        {remove.isError && <p className="error">{(remove.error as Error).message}</p>}
      </section>

      <AiChat employeeId={empId} sheetId={shId} />
    </main>
  );
}

function lineName(sheet: SheetDetail, lineId: string, t: ReturnType<typeof useI18n>["t"]): string {
  const line = sheet.lines.find((l) => l.id === lineId);
  return line ? paymentLineLabel(line, t) : lineId;
}
