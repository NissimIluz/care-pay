import { LOCALE_NAMES, LOCALES } from "../i18n";
import { useI18n } from "../i18n/I18nProvider";

// Three buttons, each named in its own language. The pressed button is the active choice.
export function LanguageSwitcher() {
  const { locale, setLocale, t } = useI18n();
  return (
    <nav className="language-switcher" aria-label={t("language")}>
      {LOCALES.map((code) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={code === locale}
          onClick={() => setLocale(code)}
        >
          {LOCALE_NAMES[code]}
        </button>
      ))}
    </nav>
  );
}
