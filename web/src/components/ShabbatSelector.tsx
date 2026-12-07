// Shabbat selector: the month's Shabbatot with checkboxes. Selecting recomputes the Shabbat
// line amount as selected count x rate. Editable only while the sheet is open.
// When the selection is below the prorated minimum, a note is shown and nothing extra is charged.
// See docs/05-payment-sheet.md section 1.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ShabbatRow, ShabbatBilling } from "../api/client";
import { shabbatNote } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import { formatDate } from "../lib/format";

export function ShabbatSelector({
  employeeId,
  sheetId,
  shabbat,
  billing,
  obligatedDays,
  daysInMonth,
  editable,
}: {
  employeeId: string;
  sheetId: string;
  shabbat: ShabbatRow[];
  billing: ShabbatBilling | null;
  obligatedDays: string;
  daysInMonth: number;
  editable: boolean;
}) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: (selections: { date: string; is_selected: boolean }[]) =>
      api.updateShabbat(employeeId, sheetId, selections),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["sheet", employeeId, sheetId] }),
  });

  const toggle = (date: string, is_selected: boolean) => {
    const selections = shabbat.map((s) => ({
      date: s.date,
      is_selected: s.date === date ? is_selected : s.is_selected,
    }));
    mutation.mutate(selections);
  };

  if (shabbat.length === 0) return <div className="subtle">{t("noShabbatot")}</div>;

  return (
    <div className="shabbat-selector">
      <div className="shabbat-dates">
        {shabbat.map((s) => (
          <label key={s.id} className="checkbox">
            <input
              type="checkbox"
              checked={s.is_selected}
              disabled={!editable || mutation.isPending}
              onChange={(e) => toggle(s.date, e.target.checked)}
            />
            {formatDate(s.date)}
          </label>
        ))}
      </div>
      {billing && billing.needs_explanation && (
        <p className="explanation">{shabbatNote(billing, obligatedDays, daysInMonth, t)}</p>
      )}
    </div>
  );
}
