import { SheetLine } from "../api/client";

export { demandLabel, paymentLineLabel } from "../i18n/labels";

export function selectableLineIds(lines: SheetLine[]): Set<string> {
  return new Set(lines.filter((line) => !line.is_summary && line.payment_status !== "paid")
    .map((line) => line.id));
}
