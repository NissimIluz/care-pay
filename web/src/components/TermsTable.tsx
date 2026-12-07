// Employment-terms table for the employee detail screen. See docs/03-employment-terms.md.
// Percentage components show their base. National Insurance is 3.6% of the total (D32).
// Amount is editable inline.
// Add employment term is a button. It opens the same term editor and closes it again.
// New and edited terms affect future sheets only (existing lines are snapshots).
import { ChangeEvent, FormEvent, useId, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, Term, TermCreate } from "../api/client";
import { componentName, frequencyLabel, methodLabel, payeeLabel, categoryLabel, calculationLabel } from "../i18n/labels";
import { useI18n } from "../i18n/I18nProvider";
import type { Translator } from "../i18n";
import {
  PAYEES,
  PAYMENT_METHODS,
  TERM_CALCULATIONS,
  TERM_CATEGORIES,
  Payee,
  PaymentMethod,
  TermCalculation,
  TermCategory,
} from "../lib/enums";
import { formatIls } from "../lib/format";

function canEditShare(term: Term): boolean {
  return term.component_key === "health_insurance";
}

function canEditSettlement(term: Term): boolean {
  return term.component_key === "pocket_money" || term.component_key === "food";
}

function canEditMinimum(term: Term): boolean {
  return term.component_key === "shabbat";
}

type Detail = { key: "minimum" | "share" | "settlement"; label: string; value: string };

function detailItems(term: Term, t: Translator): Detail[] {
  const items: Detail[] = [];
  if (canEditMinimum(term)) {
    items.push({
      key: "minimum",
      label: t("minimumShabbatot"),
      value: term.min_units == null ? "-" : String(term.min_units),
    });
  }
  if (term.employee_share_rate) {
    items.push({
      key: "share",
      label: t("employeeShare"),
      value: shareLabel(term.employee_share_rate),
    });
  }
  if (canEditSettlement(term)) {
    items.push({
      key: "settlement",
      label: t("countsAs"),
      value: term.is_advance ? t("advance") : t("addition"),
    });
  }
  return items;
}

function rateToPercent(rate: string): string {
  const [whole, frac = ""] = rate.split(".");
  const digits = `${whole}${frac}`.replace(/^0+(?=\d)/, "") || "0";
  const scale = frac.length - 2;
  if (scale <= 0) return digits + "0".repeat(-scale);
  const padded = digits.padStart(scale + 1, "0");
  const cut = padded.length - scale;
  return `${padded.slice(0, cut)}.${padded.slice(cut)}`.replace(/0+$/, "").replace(/\.$/, "");
}

function shareLabel(rate: string | null): string {
  return rate ? `${rateToPercent(rate)}%` : "-";
}

function TermDetails({ term, t }: { term: Term; t: Translator }) {
  const items = detailItems(term, t);
  if (items.length === 0) return <>-</>;
  return (
    <div className="term-details">
      {items.map((item) => (
        <div key={item.key}>
          <span className="detail-label">{item.label}:</span> {item.value}
        </div>
      ))}
    </div>
  );
}

function amountDisplay(term: Term, terms: Term[], t: Translator, locale: string): string {
  if (term.amount_type === "percent") {
    if (term.component_key === "national_insurance") {
      return t("percentOfTotal", { rate: Number(term.amount) });
    }
    const base = terms.find((item) => item.component_key === term.base_component_key);
    const stored = base ? base.name : (term.base_component_key ?? "");
    const baseName = base ? componentName(base.component_key, base.name, t) : stored;
    const name = locale === "en" ? baseName.toLowerCase() : baseName;
    return t("percentOfName", { rate: Number(term.amount), name });
  }
  if (term.frequency === "per_unit") return t("perShabbat", { amount: formatIls(term.amount) });
  if (term.frequency === "weekly") return t("perWeek", { amount: formatIls(term.amount) });
  return t("perMonth", { amount: formatIls(term.amount) });
}

function methodsDisplay(term: Term, t: Translator): string {
  return term.methods
    .map((m) => {
      const label = methodLabel(m.method, t);
      return m.is_default ? t("methodDefault", { method: label }) : label;
    })
    .join(", ");
}

type Draft = {
  name: string;
  category: TermCategory;
  calculation: TermCalculation;
  amount: string;
  base_component_key: string;
  payee: Payee;
  sharePercent: string;
  methods: PaymentMethod[];
  default_method: PaymentMethod;
};

const EMPTY: Draft = {
  name: "",
  category: "earning",
  calculation: "monthly",
  amount: "",
  base_component_key: "",
  payee: "employee",
  sharePercent: "",
  methods: ["bank_transfer"],
  default_method: "bank_transfer",
};

function percentToRate(raw: string): string | null {
  const text = raw.trim();
  if (!text) return null;
  if (!/^\d+(\.\d+)?$/.test(text)) {
    throw new Error("Employee share must be a percent from 0 to 100.");
  }
  const [whole, frac = ""] = text.split(".");
  const digits = `${whole}${frac}`.replace(/^0+(?=\d)/, "");
  const scale = frac.length + 2;
  const padded = digits.padStart(scale + 1, "0");
  const cut = padded.length - scale;
  const rate = `${padded.slice(0, cut)}.${padded.slice(cut)}`;
  const numeric = Number(rate);
  if (!Number.isFinite(numeric) || numeric < 0 || numeric > 1) {
    throw new Error("Employee share must be a percent from 0 to 100.");
  }
  return numeric === 0 ? null : rate;
}

function toPayload(draft: Draft): TermCreate {
  const percent = draft.calculation === "percent";
  const weekly = draft.calculation === "weekly";
  return {
    name: draft.name.trim(),
    category: draft.category,
    frequency: weekly ? "weekly" : "monthly",
    amount_type: percent ? "percent" : "fixed_ils",
    amount: draft.amount.trim(),
    base_component_key: percent ? draft.base_component_key : null,
    payee: draft.payee,
    employee_share_rate: percentToRate(draft.sharePercent),
    methods: draft.methods,
    default_method: draft.default_method,
  };
}

export function TermsTable({ employeeId, terms }: { employeeId: string; terms: Term[] }) {
  const queryClient = useQueryClient();
  const { locale, t } = useI18n();
  const [editing, setEditing] = useState<{
    id: string;
    field: "amount" | "share" | "settlement" | "minimum";
  } | null>(null);
  const [advanceDraft, setAdvanceDraft] = useState(false);
  const [amountDraft, setAmountDraft] = useState("");
  const [shareDraft, setShareDraft] = useState("");
  const [minimumDraft, setMinimumDraft] = useState("");
  const [shareError, setShareError] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [localError, setLocalError] = useState<string | null>(null);
  const [editorOpen, setEditorOpen] = useState(false);
  const editorId = useId();

  const update = useMutation({
    mutationFn: (args: { termId: string; body: Record<string, unknown> }) =>
      api.updateTerm(employeeId, args.termId, args.body),
    onSuccess: () => {
      setEditing(null);
      setShareError(null);
      queryClient.invalidateQueries({ queryKey: ["employee", employeeId] });
    },
  });

  const create = useMutation({
    mutationFn: (body: TermCreate) => api.createTerm(employeeId, body),
    onSuccess: () => {
      setDraft(EMPTY);
      setLocalError(null);
      setEditorOpen(false);
      queryClient.invalidateQueries({ queryKey: ["employee", employeeId] });
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!draft.name.trim()) {
      setLocalError(t("enterName"));
      return;
    }
    if (!/^\d+(\.\d+)?$/.test(draft.amount.trim())) {
      setLocalError(t("enterAmount"));
      return;
    }
    if (draft.calculation === "percent" && !draft.base_component_key) {
      setLocalError(t("choosePercentBase"));
      return;
    }
    if (draft.methods.length === 0 || !draft.methods.includes(draft.default_method)) {
      setLocalError(t("chooseMethod"));
      return;
    }
    let body: TermCreate;
    try {
      body = toPayload(draft);
    } catch (error) {
      setLocalError(t("shareRange"));
      return;
    }
    setLocalError(null);
    create.mutate(body);
  };

  const setField =
    <K extends keyof Draft>(field: K) =>
    (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setDraft((current) => ({ ...current, [field]: event.target.value }));
    };

  const toggleMethod = (method: PaymentMethod) => {
    setDraft((current) => {
      const selected = current.methods.includes(method)
        ? current.methods.filter((item) => item !== method)
        : [...current.methods, method];
      const defaultMethod = selected.includes(current.default_method)
        ? current.default_method
        : selected[0] ?? current.default_method;
      return { ...current, methods: selected, default_method: defaultMethod };
    });
  };

  const amountLabel =
    draft.calculation === "percent"
      ? t("ratePercent")
      : draft.calculation === "weekly"
        ? t("amountPerWeek")
        : t("amountPerMonth");
  const baseChoices = terms.filter((term) => term.is_active);

  const saveShare = (termId: string) => {
    try {
      update.mutate({ termId, body: { employee_share_rate: percentToRate(shareDraft) } });
      setShareError(null);
    } catch (error) {
      setShareError(t("shareRange"));
    }
  };

  const saveMinimum = (termId: string) => {
    if (!/^\d+$/.test(minimumDraft.trim())) {
      setShareError(t("minimumWhole"));
      return;
    }
    setShareError(null);
    update.mutate({ termId, body: { min_units: Number(minimumDraft.trim()) } });
  };

  return (
    <section className="card">
      <h2>{t("employmentTerms")}</h2>
      <table className="data-table">
        <thead>
          <tr>
            <th>{t("component")}</th>
            <th>{t("category")}</th>
            <th>{t("frequency")}</th>
            <th>{t("amount")}</th>
            <th>{t("payee")}</th>
            <th>{t("methods")}</th>
            <th>{t("additionalDetails")}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {terms.map((term) => (
            <tr key={term.id} className={term.is_active ? "" : "muted"}>
              <td>{componentName(term.component_key, term.name, t)}</td>
              <td>{categoryLabel(term.category, t)}</td>
              <td>{frequencyLabel(term.frequency, t)}</td>
              <td>
                {editing?.id === term.id && editing.field === "amount" ? (
                  <span className="inline-edit">
                    <input value={amountDraft} onChange={(e) => setAmountDraft(e.target.value)} />
                    <button
                      onClick={() => update.mutate({ termId: term.id, body: { amount: amountDraft } })}
                      disabled={update.isPending}
                    >
                      {t("save")}
                    </button>
                    <button className="link" onClick={() => setEditing(null)}>
                      {t("cancel")}
                    </button>
                  </span>
                ) : (
                  amountDisplay(term, terms, t, locale)
                )}
              </td>
              <td>{payeeLabel(term.payee, t)}</td>
              <td>{methodsDisplay(term, t)}</td>
              <td>
                {editing?.id === term.id && editing.field === "share" ? (
                  <span className="inline-edit">
                    <input
                      value={shareDraft}
                      onChange={(e) => setShareDraft(e.target.value)}
                      inputMode="decimal"
                      aria-label={t("shareFor", { name: componentName(term.component_key, term.name, t) })}
                    />
                    <button onClick={() => saveShare(term.id)} disabled={update.isPending}>
                      {t("save")}
                    </button>
                    <button className="link" onClick={() => setEditing(null)}>
                      {t("cancel")}
                    </button>
                  </span>
                ) : editing?.id === term.id && editing.field === "settlement" ? (
                  <span className="inline-edit">
                    <select
                      aria-label={t("countsAsFor", { name: componentName(term.component_key, term.name, t) })}
                      value={advanceDraft ? "advance" : "addition"}
                      onChange={(event) => setAdvanceDraft(event.target.value === "advance")}
                    >
                      <option value="addition">{t("additionToSalary")}</option>
                      <option value="advance">{t("advanceOnSalary")}</option>
                    </select>
                    <button
                      onClick={() =>
                        update.mutate({ termId: term.id, body: { is_advance: advanceDraft } })
                      }
                      disabled={update.isPending}
                    >
                      {t("save")}
                    </button>
                    <button className="link" onClick={() => setEditing(null)}>
                      {t("cancel")}
                    </button>
                  </span>
                ) : editing?.id === term.id && editing.field === "minimum" ? (
                  <span className="inline-edit">
                    <input
                      value={minimumDraft}
                      onChange={(e) => setMinimumDraft(e.target.value)}
                      inputMode="numeric"
                      aria-label={t("minimumFor", { name: componentName(term.component_key, term.name, t) })}
                    />
                    <button onClick={() => saveMinimum(term.id)} disabled={update.isPending}>
                      {t("save")}
                    </button>
                    <button className="link" onClick={() => setEditing(null)}>
                      {t("cancel")}
                    </button>
                  </span>
                ) : (
                  <TermDetails term={term} t={t} />
                )}
              </td>
              <td>
                {editing?.id !== term.id && (
                  <span className="inline-edit">
                    <button
                      className="link"
                      onClick={() => {
                        setEditing({ id: term.id, field: "amount" });
                        setAmountDraft(term.amount);
                        setShareError(null);
                      }}
                    >
                      {t("editAmount")}
                    </button>
                    {canEditShare(term) && (
                      <button
                        className="link"
                        onClick={() => {
                          setEditing({ id: term.id, field: "share" });
                          setShareDraft(
                            term.employee_share_rate ? rateToPercent(term.employee_share_rate) : "",
                          );
                          setShareError(null);
                        }}
                      >
                        {t("editShare")}
                      </button>
                    )}
                    {canEditSettlement(term) && (
                      <button
                        className="link"
                        onClick={() => {
                          setEditing({ id: term.id, field: "settlement" });
                          setAdvanceDraft(term.is_advance);
                        }}
                      >
                        {t("editSettlement")}
                      </button>
                    )}
                    {canEditMinimum(term) && (
                      <button
                        className="link"
                        onClick={() => {
                          setEditing({ id: term.id, field: "minimum" });
                          setMinimumDraft(term.min_units == null ? "" : String(term.min_units));
                          setShareError(null);
                        }}
                      >
                        {t("editMinimum")}
                      </button>
                    )}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {shareError && <p className="error">{shareError}</p>}
      {update.isError && <p className="error">{(update.error as Error).message}</p>}

      <div className="term-editor">
        <button
          type="button"
          aria-expanded={editorOpen}
          aria-controls={editorId}
          onClick={() => setEditorOpen((open) => !open)}
        >
          {t("addEmploymentTerm")}
        </button>
        {editorOpen && (
          <form id={editorId} onSubmit={onSubmit}>
            <p className="subtle">{t("futureSheets")}</p>
            <div className="field-grid">
              <label>
                {t("name")}
                <input value={draft.name} onChange={setField("name")} />
              </label>
              <label>
                {t("category")}
                <select value={draft.category} onChange={setField("category")}>
                  {TERM_CATEGORIES.map((category) => (
                    <option key={category} value={category}>
                      {categoryLabel(category, t)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("calculation")}
                <select value={draft.calculation} onChange={setField("calculation")}>
                  {TERM_CALCULATIONS.map((calculation) => (
                    <option key={calculation} value={calculation}>
                      {calculationLabel(calculation, t)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {amountLabel}
                <input value={draft.amount} onChange={setField("amount")} inputMode="decimal" />
              </label>
              {draft.calculation === "percent" && (
                <label>
                  {t("percentOf")}
                  <select value={draft.base_component_key} onChange={setField("base_component_key")}>
                    <option value="">{t("chooseComponent")}</option>
                    {baseChoices.map((term) => (
                      <option key={term.id} value={term.component_key}>
                        {componentName(term.component_key, term.name, t)}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                {t("payee")}
                <select value={draft.payee} onChange={setField("payee")}>
                  {PAYEES.map((payee) => (
                    <option key={payee} value={payee}>
                      {payeeLabel(payee, t)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("employeeSharePercent")}
                <input
                  value={draft.sharePercent}
                  onChange={setField("sharePercent")}
                  inputMode="decimal"
                />
              </label>
            </div>
            <fieldset className="term-methods">
              <legend>{t("paymentMethods")}</legend>
              {PAYMENT_METHODS.map((method) => (
                <label key={method} className="checkbox">
                  <input
                    type="checkbox"
                    checked={draft.methods.includes(method)}
                    onChange={() => toggleMethod(method)}
                  />
                  {methodLabel(method, t)}
                </label>
              ))}
              <label>
                {t("defaultMethod")}
                <select value={draft.default_method} onChange={setField("default_method")}>
                  {draft.methods.map((method) => (
                    <option key={method} value={method}>
                      {methodLabel(method, t)}
                    </option>
                  ))}
                </select>
              </label>
            </fieldset>
            {localError && <p className="error">{localError}</p>}
            {create.isError && <p className="error">{(create.error as Error).message}</p>}
            <button type="submit" disabled={create.isPending}>
              {create.isPending ? t("adding") : t("addTerm")}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}
