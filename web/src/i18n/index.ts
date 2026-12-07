import { en, type MessageKey } from "./en";
import { he } from "./he";
import { hi } from "./hi";

export type { MessageKey };

export const LOCALES = ["en", "he", "hi"] as const;
export type Locale = (typeof LOCALES)[number];

export const LOCALE_NAMES: Record<Locale, string> = {
  en: "English",
  he: "עברית",
  hi: "हिन्दी",
};

const CATALOGS = { en, he, hi } as const;

export function isLocale(value: string | null | undefined): value is Locale {
  return value === "en" || value === "he" || value === "hi";
}

export function translate(
  locale: Locale,
  key: MessageKey,
  vars?: Record<string, string | number>,
): string {
  const template = CATALOGS[locale][key] ?? en[key];
  if (!vars) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, name: string) =>
    vars[name] === undefined || vars[name] === null ? "" : String(vars[name]),
  );
}

export type Translator = (
  key: MessageKey,
  vars?: Record<string, string | number>,
) => string;
