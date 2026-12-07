import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Term } from "../api/client";
import { TermsTable } from "./TermsTable";

function term(overrides: Partial<Term> & Pick<Term, "id" | "component_key" | "name">): Term {
  return {
    category: "earning",
    frequency: "monthly",
    amount_type: "fixed_ils",
    amount: "100.00",
    base_component_key: null,
    payee: "employee",
    employee_share_rate: null,
    is_advance: false,
    min_units: null,
    is_active: true,
    sort_order: 0,
    methods: [{ method: "bank_transfer", is_default: true }],
    ...overrides,
  };
}

const terms: Term[] = [
  term({
    id: "term-shabbat",
    component_key: "shabbat",
    name: "Shabbat pay",
    frequency: "per_unit",
    amount_type: "per_unit",
    amount: "440.00",
    min_units: 4,
  }),
  term({
    id: "term-pocket",
    component_key: "pocket_money",
    name: "Pocket money",
    frequency: "weekly",
    amount: "100.00",
  }),
  term({
    id: "term-food",
    component_key: "food",
    name: "Food",
    frequency: "weekly",
    amount: "200.00",
  }),
  term({
    id: "term-insurance",
    component_key: "health_insurance",
    name: "Insurance",
    category: "employer_cost",
    amount: "280.00",
    payee: "insurance_company",
    employee_share_rate: "0.5000",
  }),
  {
    id: "term-1",
    component_key: "base_salary",
    name: "Base salary",
    category: "earning",
    frequency: "monthly",
    amount_type: "fixed_ils",
    amount: "6500.00",
    base_component_key: null,
    payee: "employee",
    employee_share_rate: null,
    is_advance: false,
    min_units: null,
    is_active: true,
    sort_order: 0,
    methods: [{ method: "bank_transfer", is_default: true }],
  },
  {
    id: "term-2",
    component_key: "national_insurance",
    name: "National Insurance",
    category: "employer_cost",
    frequency: "monthly",
    amount_type: "percent",
    amount: "3.60",
    base_component_key: "base_salary",
    payee: "national_insurance",
    employee_share_rate: null,
    is_advance: false,
    min_units: null,
    is_active: true,
    sort_order: 4,
    methods: [{ method: "bank_transfer", is_default: true }],
  },
];

function renderTable() {
  const client = new QueryClient();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TermsTable employeeId="worker-id" terms={terms} />
    </QueryClientProvider>,
  );
}

describe("employment terms editor", () => {
  it("keeps the add-term editor closed until the button is used", () => {
    const html = renderTable();
    expect(html).toContain("Base salary");
    expect(html).toContain("3.6% of the total");
    expect(html).toContain("Additional details");
    expect(html).not.toContain(">Employee share<");
    expect(html).not.toContain(">Counts as<");
    expect(html).toContain("Minimum Shabbatot:</span> 4");
    expect(html).toContain("Employee share:");
    expect(html).toContain("Counts as:");
    expect(html).toContain("Edit amount");
    expect(html.match(/Edit share/g)).toHaveLength(1);
    expect(html.match(/Edit settlement/g)).toHaveLength(2);
    expect(html.match(/Edit minimum/g)).toHaveLength(1);
    expect(html).toContain("Addition");
    expect(html).toContain("50%");
    expect(html).toContain("Add employment term");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain("Added terms are included on future payment sheets.");
    expect(html).not.toContain("Amount per month (ILS)");
    expect(html).not.toContain(">Add term<");
  });
});
