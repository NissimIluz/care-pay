import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { BankAccount } from "../api/client";
import { BankAccountsSection } from "./BankAccountsSection";

const accounts: BankAccount[] = [
  {
    id: "account-1",
    bank_name: "Leumi",
    bank_code: "10",
    branch_number: "800",
    account_number: "111111",
    account_holder_name: "Dana Levi",
  },
  {
    id: "account-2",
    bank_name: "Hapoalim",
    bank_code: null,
    branch_number: null,
    account_number: "222222",
    account_holder_name: null,
  },
];

function renderSection(rows: BankAccount[]) {
  const client = new QueryClient();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <BankAccountsSection employeeId="worker-id" accounts={rows} />
    </QueryClientProvider>,
  );
}

describe("employee bank accounts", () => {
  it("lists every stored account and offers add only", () => {
    const html = renderSection(accounts);
    expect(html).toContain("Leumi");
    expect(html).toContain("111111");
    expect(html).toContain("Hapoalim");
    expect(html).toContain("222222");
    expect(html).toContain("Add bank account");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain("Bank name");
    expect(html).not.toContain("Account number");
    expect(html).not.toContain(">Add account<");
    expect(html).not.toContain("Delete");
    expect(html).not.toContain("Edit");
    expect(html).not.toContain(">Save<");
  });

  it("shows the empty state and keeps the add form closed", () => {
    const html = renderSection([]);
    expect(html).toContain("No bank account on file.");
    expect(html).toContain("Add bank account");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain("Bank name");
  });
});
