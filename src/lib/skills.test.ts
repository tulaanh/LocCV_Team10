import { expect, it } from "vitest";
import { parseSkills, skillMatch } from "./skills";

it("recognizes aliases without substring false positives or duplicate weighting", () => {
  const owned = parseSkills(" JS, ReactJS; react\nTS, ");
  expect(owned).toEqual(["javascript", "react", "typescript"]);
  expect(skillMatch(["Java", "JavaScript", "React", "ReactJS", "SQL"], owned)).toEqual({
    matched: ["JavaScript", "ReactJS"], missing: ["Java", "SQL"], total: 4, percent: 50,
  });
});
it("does not invent a score for jobs without listed skills", () => {
  expect(skillMatch([], ["react"]).percent).toBeNull();
  expect(skillMatch(["React"], []).percent).toBe(0);
});
