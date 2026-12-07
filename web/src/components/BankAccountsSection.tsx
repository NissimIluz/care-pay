// Bank accounts on the employee detail screen. Adding inserts a new row.
// Existing rows are shown and are not edited or deleted here. See docs/04-screens.md.
import { ChangeEvent, FormEvent, useId, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, BankAccount } from "../api/client";
import { useI18n } from "../i18n/I18nProvider";

const EMPTY = {
  bank_name: "",
  bank_code: "",
  branch_number: "",
  account_number: "",
  account_holder_name: "",
};

type FormValues = typeof EMPTY;

function payload(values: FormValues): Partial<Omit<BankAccount, "id">> {
  return {
    bank_name: values.bank_name.trim() || null,
    bank_code: values.bank_code.trim() || null,
    branch_number: values.branch_number.trim() || null,
    account_number: values.account_number.trim() || null,
    account_holder_name: values.account_holder_name.trim() || null,
  };
}

export function BankAccountsSection({
  employeeId,
  accounts,
}: {
  employeeId: string;
  accounts: BankAccount[];
}) {
  const queryClient = useQueryClient();
  const { t } = useI18n();
  const [values, setValues] = useState<FormValues>(EMPTY);
  const [localError, setLocalError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const formId = useId();

  const add = useMutation({
    mutationFn: (body: Partial<Omit<BankAccount, "id">>) => api.addBankAccount(employeeId, body),
    onSuccess: () => {
      setValues(EMPTY);
      setLocalError(null);
      setFormOpen(false);
      queryClient.invalidateQueries({ queryKey: ["employee", employeeId] });
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const body = payload(values);
    if (!Object.values(body).some(Boolean)) {
      setLocalError(t("enterBankDetail"));
      return;
    }
    setLocalError(null);
    add.mutate(body);
  };

  const setField = (field: keyof FormValues) => (event: ChangeEvent<HTMLInputElement>) => {
    setValues((current) => ({ ...current, [field]: event.target.value }));
  };

  return (
    <section className="card">
      <h2>{t("bankAccount")}</h2>
      {accounts.length === 0 ? (
        <p>{t("noBank")}</p>
      ) : (
        accounts.map((account) => (
          <ul key={account.id} className="plain bank-account-record">
            <li>{t("bankLine", { value: account.bank_name ?? "-" })}</li>
            <li>{t("bankCodeLine", { value: account.bank_code ?? "-" })}</li>
            <li>{t("branchLine", { value: account.branch_number ?? "-" })}</li>
            <li>{t("accountLine", { value: account.account_number ?? "-" })}</li>
            <li>{t("holderLine", { value: account.account_holder_name ?? "-" })}</li>
          </ul>
        ))
      )}

      <div className="bank-editor">
        <button
          type="button"
          aria-expanded={formOpen}
          aria-controls={formId}
          onClick={() => setFormOpen((open) => !open)}
        >
          {t("addBankAccount")}
        </button>
        {formOpen && (
          <form id={formId} onSubmit={onSubmit}>
            <div className="field-grid">
              <label>
                {t("bankName")}
                <input value={values.bank_name} onChange={setField("bank_name")} />
              </label>
              <label>
                {t("bankCode")}
                <input value={values.bank_code} onChange={setField("bank_code")} />
              </label>
              <label>
                {t("branchNumber")}
                <input value={values.branch_number} onChange={setField("branch_number")} />
              </label>
              <label>
                {t("accountNumber")}
                <input value={values.account_number} onChange={setField("account_number")} />
              </label>
              <label>
                {t("accountHolderName")}
                <input
                  value={values.account_holder_name}
                  onChange={setField("account_holder_name")}
                />
              </label>
            </div>
            {localError && <p className="error">{localError}</p>}
            {add.isError && <p className="error">{(add.error as Error).message}</p>}
            <button type="submit" disabled={add.isPending}>
              {add.isPending ? t("adding") : t("addAccount")}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}
