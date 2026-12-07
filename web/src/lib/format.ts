// Money and date formatting helpers. Amounts arrive from the API as decimal strings; keep the
// raw string for precision and format for display only.

export function formatIls(amount: string | number): string {
  const n = typeof amount === "string" ? Number(amount) : amount;
  return new Intl.NumberFormat("he-IL", {
    style: "currency",
    currency: "ILS",
    maximumFractionDigits: 2,
  }).format(n);
}

export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat("he-IL").format(new Date(iso));
}

export function formatPeriod(year: number, month: number, locale: "en" | "he" | "hi" = "en"): string {
  const tag = locale === "he" ? "he" : locale === "hi" ? "hi" : "en";
  return new Intl.DateTimeFormat(tag, { month: "long", year: "numeric" }).format(
    new Date(year, month - 1, 1),
  );
}
