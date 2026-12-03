import { afterEach, expect, test, vi } from "vitest";
import { RecruiterCache } from "./recruiterCache";

afterEach(() => vi.useRealTimers());

test("recruiter cache expires and is isolated per workspace", () => {
  vi.useFakeTimers(); vi.setSystemTime(1000);
  const cache = new RecruiterCache();
  cache.set("job-a", { total: 2 }, cache.currentGeneration());
  expect(cache.get("job-a")).toEqual({ total: 2 });
  expect(new RecruiterCache().get("job-a")).toBeNull();
  vi.setSystemTime(16_000);
  expect(cache.get("job-a")).toBeNull();
});

test("invalidating data prevents an older response from repopulating the cache", () => {
  const cache = new RecruiterCache();
  const generation = cache.currentGeneration();
  cache.set("job-a", "old", generation);
  cache.clear();
  cache.set("job-a", "late response", generation);
  expect(cache.get("job-a")).toBeNull();
  cache.set("job-a", "new", cache.currentGeneration());
  expect(cache.get("job-a")).toBe("new");
});
