// Reports are generated fresh on the server and opened for printing / saving as PDF (D23).
import { api } from "../api/client";
import { useI18n } from "../i18n/I18nProvider";
import { formatPeriod } from "../lib/format";

export function ReportExportButtons({ employeeId, sheetId, period }: {
  employeeId: string;
  sheetId: string;
  period: { year: number; month: number };
}) {
  const { locale, t } = useI18n();
  const month = formatPeriod(period.year, period.month, locale);
  return (
    <div className="report-exports">
      <a className="button-link" href={api.reportUrl(employeeId, sheetId, "employee", locale)}
        target="_blank" rel="noopener noreferrer" aria-label={t("exportEmployeeFor", { month })}>
        {t("exportEmployee")}
      </a>
      <a className="button-link" href={api.reportUrl(employeeId, sheetId, "internal", locale)}
        target="_blank" rel="noopener noreferrer" aria-label={t("exportInternalFor", { month })}>
        {t("exportInternal")}
      </a>
      <a className="button-link" href={api.reportUrl(employeeId, sheetId, "payslip", locale)}
        target="_blank" rel="noopener noreferrer" aria-label={t("exportPayslipFor", { month })}>
        {t("exportPayslip")}
      </a>
    </div>
  );
}
