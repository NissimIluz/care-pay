// Screen 1: employees management + add. See docs/04-screens.md.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { EmployeeForm } from "../components/EmployeeForm";
import { useI18n } from "../i18n/I18nProvider";
import { formatDate } from "../lib/format";

export function EmployeesPage() {
  const { t } = useI18n();
  const [showForm, setShowForm] = useState(false);
  const { data: employees, isLoading, isError, error } = useQuery({
    queryKey: ["employees"],
    queryFn: api.listEmployees,
  });

  return (
    <main className="page">
      <header className="page-header">
        <h1>{t("employees")}</h1>
        <button onClick={() => setShowForm((s) => !s)}>
          {showForm ? t("closeForm") : t("addEmployee")}
        </button>
      </header>

      {showForm && <EmployeeForm />}

      {isLoading && <p>{t("loading")}</p>}
      {isError && <p className="error">{(error as Error).message}</p>}

      {employees && employees.length === 0 && (
        <p>{t("noEmployees")}</p>
      )}

      {employees && employees.length > 0 && (
        <table className="data-table">
          <thead>
            <tr>
              <th>{t("name")}</th>
              <th>{t("workStartDate")}</th>
              <th>{t("status")}</th>
            </tr>
          </thead>
          <tbody>
            {employees.map((e) => (
              <tr key={e.id}>
                <td>
                  <Link to={`/employees/${e.id}`}>
                    {e.first_name} {e.last_name}
                  </Link>
                </td>
                <td>{formatDate(e.work_start_date)}</td>
                <td>{e.is_active ? t("active") : t("inactive")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
