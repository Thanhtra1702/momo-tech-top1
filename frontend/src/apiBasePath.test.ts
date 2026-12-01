import { afterEach, describe, expect, it, vi } from "vitest";
import { apiPath, login, streamChat } from "./api";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("API base path", () => {
  it("keeps API calls root-relative for local builds by default", () => {
    expect(apiPath("/chat")).toBe("/chat");
  });

  it("prefixes API paths with the API Gateway stage base", () => {
    expect(apiPath("/chat", "/prod/")).toBe("/prod/chat");
    expect(apiPath("/live/events?q=concert")).toBe("/live/events?q=concert");
  });

  it("normalizes a missing trailing slash on the configured base", () => {
    expect(apiPath("/auth/login", "/prod")).toBe("/prod/auth/login");
  });

  it("uses the stage base for both JSON and SSE fetches", async () => {
    const values = new Map<string, string>();
    vi.stubGlobal("sessionStorage", {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
      removeItem: (key: string) => values.delete(key),
    });
    vi.stubEnv("BASE_URL", "/prod/");
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ token: "token", username: "demo" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        body: new ReadableStream<Uint8Array>({ start(controller) { controller.close(); } }),
      });
    vi.stubGlobal("fetch", fetchMock);

    await login("demo", "secret");
    await streamChat({ message: "Xin chào", mode: "fast", session_id: "session-1" }, () => undefined);

    expect(fetchMock.mock.calls[0][0]).toBe("/prod/auth/login");
    expect(fetchMock.mock.calls[1][0]).toBe("/prod/chat");
  });
});
