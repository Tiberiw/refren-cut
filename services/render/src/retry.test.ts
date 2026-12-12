import { describe, expect, it } from "vitest";
import { withRetry } from "./retry";

describe("withRetry", () => {
  it("retries a failed render once and returns the second result", async () => {
    let calls = 0;
    const seen: string[] = [];
    const out = await withRetry(async () => {
      calls++;
      if (calls === 1) throw new Error("Failed to fetch … net::ERR_NETWORK_CHANGED");
      return 42;
    }, 2, (e) => seen.push(String(e)));
    expect(out).toBe(42);
    expect(calls).toBe(2);
    expect(seen).toHaveLength(1);
  });

  it("gives up after the last attempt with the last error", async () => {
    let calls = 0;
    await expect(withRetry(async () => {
      calls++;
      throw new Error(`boom ${calls}`);
    }, 2)).rejects.toThrow("boom 2");
    expect(calls).toBe(2);
  });
});
