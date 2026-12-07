import { Navigate, Route, Routes } from "react-router-dom";
import { EmployeesPage } from "./pages/EmployeesPage";
import { EmployeeDetailPage } from "./pages/EmployeeDetailPage";
import { PaymentSheetPage } from "./pages/PaymentSheetPage";
import { LanguageSwitcher } from "./components/LanguageSwitcher";
import { SetupNotices } from "./components/SetupNotices";
import { I18nProvider } from "./i18n/I18nProvider";

// Routes follow docs/04-screens.md. Everything is addressed by the employee GUID.
export function App() {
  return (
    <I18nProvider>
      <header className="app-bar">
        <span className="brand">CarePay</span>
        <LanguageSwitcher />
      </header>
      <SetupNotices />
      <Routes>
        <Route path="/" element={<Navigate to="/employees" replace />} />
        <Route path="/employees" element={<EmployeesPage />} />
        <Route path="/employees/:employeeId" element={<EmployeeDetailPage />} />
        <Route
          path="/employees/:employeeId/sheets/:sheetId"
          element={<PaymentSheetPage />}
        />
      </Routes>
    </I18nProvider>
  );
}
