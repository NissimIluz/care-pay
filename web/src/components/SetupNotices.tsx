// Shown when a downloaded copy is running on the example .env and a feature
// still needs a value filled in on this machine. See docs/06-ai-assistant.md.
import { useQuery } from "@tanstack/react-query";
import { api, SetupNotice } from "../api/client";
import { useI18n } from "../i18n/I18nProvider";

export function assistantMessage(notices: SetupNotice[] | undefined): string | null {
  return notices?.find((notice) => notice.feature === "assistant")?.message ?? null;
}

export function SetupBanner({ notices }: { notices: SetupNotice[] }) {
  const { t } = useI18n();
  if (notices.length === 0) return null;
  return (
    <div className="banner warning" role="status">
      {notices.map((notice) => (
        <p key={notice.feature}>
          {notice.feature === "assistant" ? t("assistantOff") : notice.message}
        </p>
      ))}
    </div>
  );
}

export function SetupNotices() {
  const { data } = useQuery({
    queryKey: ["setup"],
    queryFn: api.setup,
    staleTime: 60_000,
  });
  if (!data || data.notices.length === 0) return null;
  return (
    <div className="setup-notices">
      <SetupBanner notices={data.notices} />
    </div>
  );
}
