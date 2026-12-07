// Add-employee form (personal details + bank account section). See docs/04-screens.md.
// POST /api/employees (server generates the GUID and auto-seeds employment terms); on success
// navigate to /employees/:newId.
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api, EmployeeCreate } from "../api/client";
import { useI18n } from "../i18n/I18nProvider";

type FormValues = {
  first_name: string;
  last_name: string;
  work_start_date: string;
  bank_name: string;
  bank_code: string;
  branch_number: string;
  account_number: string;
  account_holder_name: string;
};

export function EmployeeForm() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>();

  const mutation = useMutation({
    mutationFn: (body: EmployeeCreate) => api.createEmployee(body),
    onSuccess: (employee) => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      navigate(`/employees/${employee.id}`);
    },
  });

  const onSubmit = (v: FormValues) => {
    mutation.mutate({
      first_name: v.first_name,
      last_name: v.last_name,
      work_start_date: v.work_start_date,
      bank_account: {
        bank_name: v.bank_name || null,
        bank_code: v.bank_code || null,
        branch_number: v.branch_number || null,
        account_number: v.account_number || null,
        account_holder_name: v.account_holder_name || null,
      },
    });
  };

  return (
    <form className="card" onSubmit={handleSubmit(onSubmit)}>
      <h2>{t("addEmployee")}</h2>
      <div className="field-grid">
        <label>
          {t("firstName")}
          <input {...register("first_name", { required: true })} />
          {errors.first_name && <span className="error">{t("required")}</span>}
        </label>
        <label>
          {t("lastName")}
          <input {...register("last_name", { required: true })} />
          {errors.last_name && <span className="error">{t("required")}</span>}
        </label>
        <label>
          {t("workStartDateRequired")}
          <input type="date" {...register("work_start_date", { required: true })} />
          {errors.work_start_date && <span className="error">{t("required")}</span>}
        </label>
      </div>

      <h3>{t("bankAccount")}</h3>
      <div className="field-grid">
        <label>
          {t("bankName")}
          <input {...register("bank_name")} />
        </label>
        <label>
          {t("bankCode")}
          <input {...register("bank_code")} />
        </label>
        <label>
          {t("branchNumber")}
          <input {...register("branch_number")} />
        </label>
        <label>
          {t("accountNumber")}
          <input {...register("account_number")} />
        </label>
        <label>
          {t("accountHolderName")}
          <input {...register("account_holder_name")} />
        </label>
      </div>

      {mutation.isError && (
        <p className="error">{(mutation.error as Error).message}</p>
      )}
      <button type="submit" disabled={mutation.isPending}>
        {mutation.isPending ? t("saving") : t("saveEmployee")}
      </button>
    </form>
  );
}
