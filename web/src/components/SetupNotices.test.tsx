import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { SetupBanner, assistantMessage } from "./SetupNotices";

const notice = {
  feature: "assistant",
  message:
    "The assistant is off until OPENAI_API_KEY is set in .env. The rest of CarePay works without it. Save .env and restart.",
};

describe("setup notices", () => {
  it("shows each missing optional feature", () => {
    const html = renderToStaticMarkup(<SetupBanner notices={[notice]} />);
    expect(html).toContain('role="status"');
    expect(html).toContain("OPENAI_API_KEY");
    expect(html).toContain("The rest of CarePay works without it.");
  });

  it("renders nothing when every optional feature is configured", () => {
    expect(renderToStaticMarkup(<SetupBanner notices={[]} />)).toBe("");
  });

  it("finds the assistant notice for the chat panel", () => {
    expect(assistantMessage([notice])).toBe(notice.message);
    expect(assistantMessage([])).toBeNull();
    expect(assistantMessage(undefined)).toBeNull();
  });
});
