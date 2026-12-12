import { describe, expect, it } from "vitest";
import { retryableFetchError } from "./errors";

describe("retryableFetchError", () => {
  it("marks a failed frame fetch as a network change, so Remotion retries the frame", () => {
    const e = retryableFetchError(new Error("Failed to fetch http://localhost:3001/proxy?src=x. This could be caused by Chrome rejecting the request because the disk space is low."));
    expect(e.message).toContain("ERR_NETWORK_CHANGED");
    expect(e.message).toContain("http://localhost:3001/proxy?src=x");
  });

  it("leaves other errors alone (a broken file must still fail the render)", () => {
    const e = retryableFetchError(new Error("Server returned status 404 while fetching x"));
    expect(e.message).toBe("Server returned status 404 while fetching x");
  });
});
