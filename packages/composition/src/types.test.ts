import { describe, expect, it } from "vitest";
import fixture from "../../../services/api/tests/fixtures/project.json";
import { LIMITS } from "./limits";
import type { Project } from "./types";

describe("shared contract", () => {
  it("the Python fixture project satisfies the Project type", () => {
    const p: Project = fixture as Project;
    expect(p.shots).toHaveLength(2);
    expect(p.caption_style.font).toBe("Poppins ExtraBold");
  });

  it("reads limits from shared/limits.json", () => {
    expect(LIMITS.speed).toEqual([0.5, 2]);
    expect(LIMITS.ai_length).toEqual([20, 50]);
  });
});
