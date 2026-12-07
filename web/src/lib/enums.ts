// Shared enum values mirroring the backend (docs/02-data-model.md). Keep in sync; a future
// phase may fetch these from GET /api/meta/enums instead of hard-coding.

export const PAYMENT_METHODS = ["bank_transfer", "check", "cash"] as const;
export type PaymentMethod = (typeof PAYMENT_METHODS)[number];

export const SHEET_STATUSES = ["open", "pending_approval", "closed"] as const;
export type SheetStatus = (typeof SHEET_STATUSES)[number];

export const PAYEES = [
  "employee",
  "national_insurance",
  "insurance_company",
  "severance_fund",
] as const;
export type Payee = (typeof PAYEES)[number];

export const TERM_CATEGORIES = [
  "earning",
  "deduction",
  "employer_cost",
  "provision",
] as const;
export type TermCategory = (typeof TERM_CATEGORIES)[number];

export const TERM_CALCULATIONS = ["monthly", "weekly", "percent"] as const;
export type TermCalculation = (typeof TERM_CALCULATIONS)[number];

// Visible labels live in src/i18n (English, Hebrew, Hindi). These arrays are the stored codes.
