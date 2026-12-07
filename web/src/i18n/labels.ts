import type { ShabbatBilling, SheetLine } from "../api/client";
import { formatDate } from "../lib/format";
import type { MessageKey, Translator } from "./index";

const COMPONENT_KEYS: Record<string, MessageKey> = {
  base_salary: "component.base_salary",
  shabbat: "component.shabbat",
  pocket_money: "component.pocket_money",
  food: "component.food",
  national_insurance: "component.national_insurance",
  health_insurance: "component.health_insurance",
  severance: "component.severance",
};

const PAYEE_KEYS: Record<string, MessageKey> = {
  employee: "payee.employee",
  national_insurance: "payee.national_insurance",
  insurance_company: "payee.insurance_company",
  severance_fund: "payee.severance_fund",
};

const METHOD_KEYS: Record<string, MessageKey> = {
  bank_transfer: "method.bank_transfer",
  check: "method.check",
  cash: "method.cash",
};

const CATEGORY_KEYS: Record<string, MessageKey> = {
  earning: "category.earning",
  deduction: "category.deduction",
  employer_cost: "category.employer_cost",
  provision: "category.provision",
};

const CALCULATION_KEYS: Record<string, MessageKey> = {
  monthly: "calculation.monthly",
  weekly: "calculation.weekly",
  percent: "calculation.percent",
};

const FREQUENCY_KEYS: Record<string, MessageKey> = {
  monthly: "frequency.monthly",
  weekly: "frequency.weekly",
  per_unit: "frequency.per_unit",
};

const STATUS_KEYS: Record<string, MessageKey> = {
  open: "status.open",
  pending_approval: "status.pending_approval",
  closed: "status.closed",
};

const BLOCKER_KEYS: Record<string, MessageKey> = {
  unpaid: "blocker.unpaid",
  missing_reference: "blocker.missing_reference",
  missing_cash_date: "blocker.missing_cash_date",
};

function fromMap(map: Record<string, MessageKey>, code: string, t: Translator): string {
  const key = map[code];
  return key ? t(key) : code;
}

export function componentName(key: string, stored: string, t: Translator): string {
  const message = COMPONENT_KEYS[key];
  return message ? t(message) : stored;
}

export function payeeLabel(code: string, t: Translator): string {
  return fromMap(PAYEE_KEYS, code, t);
}

export function methodLabel(code: string, t: Translator): string {
  return fromMap(METHOD_KEYS, code, t);
}

export function categoryLabel(code: string, t: Translator): string {
  return fromMap(CATEGORY_KEYS, code, t);
}

export function calculationLabel(code: string, t: Translator): string {
  return fromMap(CALCULATION_KEYS, code, t);
}

export function frequencyLabel(code: string, t: Translator): string {
  return fromMap(FREQUENCY_KEYS, code, t);
}

export function statusLabel(code: string, t: Translator): string {
  return fromMap(STATUS_KEYS, code, t);
}

export function blockerLabel(code: string, t: Translator): string {
  return fromMap(BLOCKER_KEYS, code, t);
}

export function demandLabel(line: SheetLine, t?: Translator): string {
  if (line.demand_kind === "minimum") {
    return t ? t("contractMinimumAdjustment") : "Contract minimum adjustment";
  }
  if (!line.demand_date) {
    return t ? componentName(line.component_key, line.name, t) : line.name;
  }
  const prefix = t
    ? line.demand_kind === "weekly"
      ? t("weekStarting")
      : t("shabbatOn")
    : line.demand_kind === "weekly"
      ? "Week starting"
      : "Shabbat";
  return `${prefix} ${formatDate(line.demand_date)}`;
}

export function paymentLineLabel(line: SheetLine, t?: Translator): string {
  const name = t ? componentName(line.component_key, line.name, t) : line.name;
  return line.parent_line_id ? `${name} - ${demandLabel(line, t)}` : name;
}

export function shabbatNote(
  billing: ShabbatBilling,
  obligatedDays: string,
  daysInMonth: number,
  t: Translator,
): string {
  const key = billing.selected_count === 1 ? "shabbatNoteOne" : "shabbatNoteMany";
  return t(key, {
    count: billing.selected_count,
    minimum: billing.contract_minimum ?? t("none"),
    required: billing.required_units,
    days: obligatedDays,
    dim: daysInMonth,
  });
}
