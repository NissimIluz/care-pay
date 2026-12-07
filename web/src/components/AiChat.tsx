// AI assistant chat docked at the bottom of the payment sheet. See docs/06-ai-assistant.md.
// Read-only: it answers questions grounded on the current sheet; it does not mutate data.
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, ChatMessage } from "../api/client";
import { useI18n } from "../i18n/I18nProvider";
import { assistantMessage } from "./SetupNotices";

export function AiChat({ employeeId, sheetId }: { employeeId: string; sheetId: string }) {
  const setup = useQuery({
    queryKey: ["setup"],
    queryFn: api.setup,
    staleTime: 60_000,
  });
  return (
    <AiChatPanel
      employeeId={employeeId}
      sheetId={sheetId}
      unavailableMessage={assistantMessage(setup.data?.notices)}
    />
  );
}

export function AiChatPanel({
  employeeId,
  sheetId,
  unavailableMessage,
  initialOpen = false,
}: {
  employeeId: string;
  sheetId: string;
  unavailableMessage: string | null;
  initialOpen?: boolean;
}) {
  const { locale, t } = useI18n();
  const [open, setOpen] = useState(initialOpen);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");

  const ask = useMutation({
    mutationFn: (message: string) => api.aiChat(employeeId, sheetId, message, messages, locale),
    onSuccess: (res) =>
      setMessages((prev) => [...prev, { role: "assistant", content: res.reply }]),
  });

  const send = () => {
    const message = input.trim();
    if (!message || ask.isPending || unavailableMessage) return;
    setMessages((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    ask.mutate(message);
  };

  const blocked = unavailableMessage !== null;

  return (
    <section className="card ai-chat" data-assistant={blocked ? "off" : "on"}>
      <div className="page-header">
        <h2>{t("assistant")}</h2>
        <button className="link" onClick={() => setOpen((o) => !o)}>
          {open ? t("hide") : t("show")}
        </button>
      </div>
      {blocked && <p className="banner warning">{t("assistantOff")}</p>}
      {open && (
        <>
          <p className="subtle">{t("grounded")}</p>
          <div className="ai-messages">
            {messages.length === 0 && (
              <p className="subtle">{t("askExample")}</p>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`ai-msg ai-${m.role}`}>
                <strong>{m.role === "user" ? t("you") : t("assistantRole")}:</strong> {m.content}
              </div>
            ))}
            {ask.isPending && <div className="ai-msg ai-assistant subtle">{t("thinking")}</div>}
          </div>
          <div className="inline-edit">
            <input
              value={input}
              placeholder={t("askPlaceholder")}
              disabled={blocked}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") send();
              }}
            />
            <button onClick={send} disabled={blocked || ask.isPending || !input.trim()}>
              {t("send")}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
