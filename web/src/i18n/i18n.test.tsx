import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { I18nProvider } from "./I18nProvider";
import { translate } from "./index";
import { EmployeesPage } from "../pages/EmployeesPage";

describe("language selection", () => {
  it("offers English, Hebrew, and Hindi as buttons and marks the active language", () => {
    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="he">
        <LanguageSwitcher />
      </I18nProvider>,
    );
    expect(html).toContain('aria-label="שפה"');
    expect(html).toContain(">English<");
    expect(html).toContain(">עברית<");
    expect(html).toContain(">हिन्दी<");
    expect(html).toContain('lang="he" aria-pressed="true"');
    expect(html).toContain('lang="en" aria-pressed="false"');
    expect(html).toContain('lang="hi" aria-pressed="false"');
  });

  it("translates the employees screen while English stays the fallback", () => {
    const client = new QueryClient();
    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="hi">
        <QueryClientProvider client={client}>
          <EmployeesPage />
        </QueryClientProvider>
      </I18nProvider>,
    );
    expect(html).toContain("कर्मचारी");
    expect(html).toContain("कर्मचारी जोड़ें");
    expect(translate("en", "employees")).toBe("Employees");
    expect(translate("he", "addEmployee")).toBe("הוספת עובד");
  });
});
