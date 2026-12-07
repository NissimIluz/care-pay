import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { AiChatPanel } from "./AiChat";

function markup(unavailableMessage: string | null) {
  const client = new QueryClient();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <AiChatPanel
        employeeId="worker"
        sheetId="sheet"
        unavailableMessage={unavailableMessage}
        initialOpen
      />
    </QueryClientProvider>,
  );
}

describe("assistant availability", () => {
  it("shows how to finish .env and blocks questions while the assistant is off", () => {
    const html = markup(
      "The assistant is off until OPENAI_API_KEY is set in .env. The rest of CarePay works without it. Save .env and restart.",
    );
    expect(html).toContain('data-assistant="off"');
    expect(html).toContain("OPENAI_API_KEY");
    expect(html).toMatch(/<input[^>]*disabled/);
  });

  it("keeps the question box available once the assistant is configured", () => {
    const html = markup(null);
    expect(html).toContain('data-assistant="on"');
    expect(html).toContain("Ask a question about this sheet");
    expect(html).not.toMatch(/<input[^>]*disabled/);
  });
});
