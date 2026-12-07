// Screen 2: employee detail (details, bank account, employment terms, payment history).
// See docs/04-screens.md. Navigated to by employee GUID.
import { Fragment, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { BankAccountsSection } from "../components/BankAccountsSection";
import { TermsTable } from "../components/TermsTable";
import { PayeeTotalsPanel } from "../components/PayeeTotalsPanel";
import { ReportExportButtons } from "../components/ReportExportButtons";
import { formatDate, formatIls, formatPeriod } from "../lib/format";
import { payeeLabel, statusLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";

export function EmployeeDetailPage() {
  const { employeeId } = useParams<{ employeeId: string }>();
  const id = employeeId!;
  const navigate = useNavigate();
  const { locale, t } = useI18n();

  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);

  const { data: employee, isLoading, isError, error } = useQuery({
    queryKey: ["employee", id],
    queryFn: () => api.getEmployee(id),
  });

  const queryClient = useQueryClient();
  const createSheet = useMutation({
    mutationFn: () => api.createSheet(id, year, month),
    onSuccess: (sheet) => navigate(`/employees/${id}/sheets/${sheet.id}`),
  });
  const deleteSheet = useMutation({
    mutationFn: (sheetId: string) => api.deleteSheet(id, sheetId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["employee", id] }),
  });

  if (isLoading) return <main className="page"><p>{t("loading")}</p></main>;
  if (isError) return <main className="page"><p className="error">{(error as Error).message}</p></main>;
  if (!employee) return null;

  const employeeTotal = (payeeTotals: { payee: string; to_pay: string }[]) =>
    payeeTotals.find((t) => t.payee === "employee")?.to_pay ?? "0.00";

  return (
    <main className="page">
      <p>
        <Link className="back-link" to="/employees">{t("backToEmployees")}</Link>
      </p>
      <header className="page-header">
        <h1>
          {employee.first_name} {employee.last_name}
        </h1>
        <span className={employee.is_active ? "badge" : "badge muted"}>
          {employee.is_active ? t("active") : t("inactive")}
        </span>
      </header>
      <p className="subtle">{t("guid", { id: employee.id })}</p>
      <p>{t("workStartValue", { date: formatDate(employee.work_start_date) })}</p>

      <BankAccountsSection employeeId={id} accounts={employee.bank_accounts} />

      <TermsTable employeeId={id} terms={employee.terms} />

      <section className="card">
        <h2>{t("manageMonthly")}</h2>
        <div className="inline-edit">
          <label>
            {t("year")}
            <input
              type="number"
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
            />
          </label>
          <label>
            {t("month")}
            <input
              type="number"
              min={1}
              max={12}
              value={month}
              onChange={(e) => setMonth(Number(e.target.value))}
            />
          </label>
          <button onClick={() => createSheet.mutate()} disabled={createSheet.isPending}>
            {t("openPaymentSheet")}
          </button>
        </div>
        {createSheet.isError && (
          <p className="error">{(createSheet.error as Error).message}</p>
        )}
      </section>

      <section className="card">
        <h2>{t("paymentHistory")}</h2>
        {deleteSheet.isError && (
          <p className="error">{(deleteSheet.error as Error).message}</p>
        )}
        {employee.sheets.length === 0 ? (
          <p>{t("noSheets")}</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("period")}</th>
                <th>{t("status")}</th>
                <th>{t("employeeTotal")}</th>
                <th>{t("payeeReports")}</th>
              </tr>
            </thead>
            <tbody>
              {employee.sheets.map((s) => (
                <Fragment key={s.id}>
                  <tr>
                    <td>
                      <Link to={`/employees/${id}/sheets/${s.id}`}>
                        {formatPeriod(s.period.year, s.period.month, locale)}
                      </Link>
                      {s.status === "open" && (
                        <button
                          className="danger"
                          onClick={() => {
                            if (confirm(t("deleteSheetConfirm"))) {
                              deleteSheet.mutate(s.id);
                            }
                          }}
                          disabled={deleteSheet.isPending}
                        >
                          {t("delete")}
                        </button>
                      )}
                    </td>
                    <td>
                      {statusLabel(s.status, t)}
                      {s.overdue && <span className="badge overdue">{t("overdue")}</span>}
                    </td>
                    <td>{formatIls(employeeTotal(s.payee_totals))}</td>
                    <td>
                      {s.payee_totals.map((total) => (
                        <span key={total.payee} className="chip">
                          {payeeLabel(total.payee, t)}: {formatIls(total.to_pay)}
                        </span>
                      ))}
                      <ReportExportButtons employeeId={id} sheetId={s.id} period={s.period} />
                    </td>
                  </tr>
                  <tr>
                    <td colSpan={4}>
                      <details className="payment-breakdown">
                        <summary>
                          {t("paymentBreakdown", {
                            period: formatPeriod(s.period.year, s.period.month, locale),
                          })}
                        </summary>
                        <PayeeTotalsPanel totals={s.payee_totals}
                          paymentContext={{ employeeId: id, sheetId: s.id, status: s.status }} />
                      </details>
                    </td>
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}
