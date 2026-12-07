// Thin typed wrapper around the CarePay REST API. Contract: docs/07-api.md.
// Money arrives as decimal strings; keep the raw string and format for display only.

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api";

type ApiErrorBody = { error: { code: string; message: string; details?: unknown } };

export class ApiError extends Error {
  code: string;
  status: number;
  details: unknown;
  constructor(message: string, code: string, status: number, details: unknown) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = (body as ApiErrorBody | null)?.error;
    throw new ApiError(
      err?.message ?? `Request failed: ${res.status}`,
      err?.code ?? "error",
      res.status,
      err?.details,
    );
  }
  return body as T;
}

// --------------------------------------------------------------------------- //
// Types (mirror the backend serializers)
// --------------------------------------------------------------------------- //
export type PaymentMethod = "bank_transfer" | "check" | "cash";
export type SheetStatus = "open" | "pending_approval" | "closed";
export type LinePaymentStatus = "unpaid" | "paid";
export type ReportAudience = "employee" | "internal" | "payslip";
export type Payee =
  | "employee"
  | "national_insurance"
  | "insurance_company"
  | "severance_fund";

export interface BankAccount {
  id: string;
  bank_name: string | null;
  bank_code: string | null;
  branch_number: string | null;
  account_number: string | null;
  account_holder_name: string | null;
}

export interface TermMethod {
  method: PaymentMethod;
  is_default: boolean;
}

export interface Term {
  id: string;
  component_key: string;
  name: string;
  category: string;
  frequency: string;
  amount_type: string;
  amount: string;
  base_component_key: string | null;
  payee: Payee;
  employee_share_rate: string | null;
  is_advance: boolean;
  min_units: number | null;
  is_active: boolean;
  sort_order: number;
  methods: TermMethod[];
}

export interface TermCreate {
  name: string;
  category: string;
  frequency: "monthly" | "weekly";
  amount_type: "fixed_ils" | "percent";
  amount: string;
  base_component_key?: string | null;
  payee: Payee;
  employee_share_rate?: string | null;
  methods: PaymentMethod[];
  default_method: PaymentMethod;
}

export interface EmployeeListItem {
  id: string;
  first_name: string;
  last_name: string;
  work_start_date: string;
  is_active: boolean;
}

export interface PaymentMethodTotal {
  payment_method: PaymentMethod | null;
  to_pay: string;
  paid: string;
  remaining: string;
}

export interface PayeeTotal {
  payee: Payee;
  to_pay: string;
  paid: string;
  remaining: string;
  deduction_adjustment: string;
  advance_adjustment?: string;
  advances_paid_outside_bank?: string;
  by_method: PaymentMethodTotal[];
}

export interface SheetSummary {
  id: string;
  period: { year: number; month: number };
  status: SheetStatus;
  overdue: boolean;
  payee_totals: PayeeTotal[];
}

export interface EmployeeDetail {
  id: string;
  first_name: string;
  last_name: string;
  work_start_date: string;
  is_active: boolean;
  created_at: string;
  bank_account: BankAccount | null;
  bank_accounts: BankAccount[];
  terms: Term[];
  sheets: SheetSummary[];
}

export interface SheetLine {
  id: string;
  component_key: string;
  name: string;
  payee: Payee;
  is_summary: boolean;
  parent_line_id: string | null;
  demand_date: string | null;
  demand_kind: "weekly" | "shabbat" | "minimum" | null;
  unit_rate: string | null;
  units: string | null;
  minimum_units: string | null;
  calculated_amount: string;
  employee_deduction: string;
  payment_method: PaymentMethod | null;
  payment_status: LinePaymentStatus;
  reference: string | null;
  cash_payment_date: string | null;
  cash_reference: string | null;
  paid_at: string | null;
  blockers: string[];
  allowed_methods: PaymentMethod[];
}

export interface ShabbatRow {
  id: string;
  date: string;
  is_selected: boolean;
  rate: string;
}

export interface ShabbatBilling {
  selected_count: number;
  contract_minimum: number | null;
  required_units: string;
  billed_units: string;
  needs_explanation: boolean;
  explanation?: string;
}

export interface Blocker {
  line_id: string;
  reason: string;
}

export interface SheetDetail {
  id: string;
  period: { year: number; month: number };
  status: SheetStatus;
  obligated_days: string;
  days_in_month: number;
  overdue: boolean;
  lines: SheetLine[];
  shabbat: ShabbatRow[];
  shabbat_billing: ShabbatBilling | null;
  weekly_demands: { date: string }[];
  payee_totals: PayeeTotal[];
  validation: { can_close: boolean; blockers: Blocker[] };
}

export interface EmployeeCreate {
  first_name: string;
  last_name: string;
  work_start_date: string;
  bank_account?: Partial<Omit<BankAccount, "id">>;
}

export interface LineUpdate {
  payment_method?: PaymentMethod | null;
  payment_status?: LinePaymentStatus;
  reference?: string | null;
  cash_payment_date?: string | null;
  cash_reference?: string | null;
}

export interface BulkPayResult {
  results: { line_id: string; success: boolean; reason?: string }[];
}

export interface PayGroupInput {
  payee: Payee;
  payment_method: PaymentMethod;
  reference: string;
  cash_payment_date?: string;
}

export interface PayGroupResult {
  updated_count: number;
  updated_line_ids: string[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

// --------------------------------------------------------------------------- //
// Endpoints
// --------------------------------------------------------------------------- //
export interface SetupNotice {
  feature: string;
  message: string;
}

export const api = {
  health: () => apiFetch<{ status: string }>("/health"),
  setup: () => apiFetch<{ notices: SetupNotice[] }>("/meta/setup"),

  listEmployees: () =>
    apiFetch<{ employees: EmployeeListItem[] }>("/employees").then((r) => r.employees),
  createEmployee: (body: EmployeeCreate) =>
    apiFetch<EmployeeDetail>("/employees", { method: "POST", body: JSON.stringify(body) }),
  getEmployee: (id: string) => apiFetch<EmployeeDetail>(`/employees/${id}`),
  updateEmployee: (id: string, body: Partial<EmployeeCreate> & { is_active?: boolean }) =>
    apiFetch<EmployeeDetail>(`/employees/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  putBankAccount: (id: string, body: Partial<Omit<BankAccount, "id">>) =>
    apiFetch<{ bank_account: BankAccount }>(`/employees/${id}/bank-account`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  addBankAccount: (id: string, body: Partial<Omit<BankAccount, "id">>) =>
    apiFetch<{ bank_account: BankAccount }>(`/employees/${id}/bank-accounts`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  updateTerm: (employeeId: string, termId: string, body: Record<string, unknown>) =>
    apiFetch<Term>(`/employees/${employeeId}/terms/${termId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  createTerm: (employeeId: string, body: TermCreate) =>
    apiFetch<Term>(`/employees/${employeeId}/terms`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  listSheets: (employeeId: string) =>
    apiFetch<{ sheets: SheetSummary[] }>(`/employees/${employeeId}/sheets`).then(
      (r) => r.sheets,
    ),
  createSheet: (employeeId: string, year: number, month: number) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets`, {
      method: "POST",
      body: JSON.stringify({ year, month }),
    }),
  getSheet: (employeeId: string, sheetId: string) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets/${sheetId}`),
  reportUrl: (employeeId: string, sheetId: string, audience: ReportAudience, locale?: string) => {
    const path = `${BASE_URL}/employees/${encodeURIComponent(employeeId)}/sheets/${encodeURIComponent(sheetId)}/reports/${audience}`;
    return locale === "he" || locale === "hi" ? `${path}?lang=${locale}` : path;
  },
  updateSheet: (employeeId: string, sheetId: string, obligatedDays: string) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets/${sheetId}`, {
      method: "PATCH",
      body: JSON.stringify({ obligated_days: obligatedDays }),
    }),
  updateShabbat: (
    employeeId: string,
    sheetId: string,
    selections: { date: string; is_selected: boolean }[],
  ) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets/${sheetId}/shabbat`, {
      method: "PUT",
      body: JSON.stringify({ selections }),
    }),
  updateLine: (employeeId: string, sheetId: string, lineId: string, body: LineUpdate) =>
    apiFetch<SheetLine>(`/employees/${employeeId}/sheets/${sheetId}/lines/${lineId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  bulkPay: (employeeId: string, sheetId: string, lineIds: string[]) =>
    apiFetch<BulkPayResult>(`/employees/${employeeId}/sheets/${sheetId}/lines:bulk-pay`, {
      method: "POST",
      body: JSON.stringify({ line_ids: lineIds }),
    }),
  payGroup: (employeeId: string, sheetId: string, body: PayGroupInput) =>
    apiFetch<PayGroupResult>(`/employees/${employeeId}/sheets/${sheetId}/lines:pay-group`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  submitSheet: (employeeId: string, sheetId: string) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets/${sheetId}/submit`, {
      method: "POST",
    }),
  closeSheet: (employeeId: string, sheetId: string) =>
    apiFetch<SheetDetail>(`/employees/${employeeId}/sheets/${sheetId}/close`, {
      method: "POST",
    }),
  deleteSheet: (employeeId: string, sheetId: string) =>
    apiFetch<void>(`/employees/${employeeId}/sheets/${sheetId}`, { method: "DELETE" }),

  aiChat: (
    employeeId: string,
    sheetId: string,
    message: string,
    history: ChatMessage[],
    locale?: string,
  ) =>
    apiFetch<{ reply: string }>(`/employees/${employeeId}/sheets/${sheetId}/ai/chat`, {
      method: "POST",
      body: JSON.stringify({ message, history, ...(locale ? { locale } : {}) }),
    }),
};
