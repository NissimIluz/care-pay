import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { isLocale, translate, type Locale, type MessageKey, type Translator } from "./index";

const STORAGE_KEY = "carepay.locale";

export function readStoredLocale(): Locale {
  if (typeof window === "undefined") return "en";
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (isLocale(saved)) return saved;
  } catch {
    // Private browsing can block storage. Fall through to the browser language.
  }
  const language = window.navigator.language?.toLowerCase() ?? "";
  if (language.startsWith("he")) return "he";
  if (language.startsWith("hi")) return "hi";
  return "en";
}

export interface I18nValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: Translator;
}

const fallback: I18nValue = {
  locale: "en",
  setLocale: (next: Locale) => {
    void next;
  },
  t: (key, vars) => translate("en", key, vars),
};

const I18nContext = createContext<I18nValue>(fallback);

export function I18nProvider({
  children,
  initialLocale,
}: {
  children: ReactNode;
  initialLocale?: Locale;
}) {
  const [locale, setLocaleState] = useState<Locale>(initialLocale ?? readStoredLocale);
  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // The choice still applies for this visit when storage is blocked.
    }
  }, []);

  useLayoutEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "he" ? "rtl" : "ltr";
  }, [locale]);

  const t = useCallback<Translator>(
    (key: MessageKey, vars) => translate(locale, key, vars),
    [locale],
  );
  const value = useMemo(() => ({ locale, setLocale, t }), [locale, setLocale, t]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  return useContext(I18nContext);
}
