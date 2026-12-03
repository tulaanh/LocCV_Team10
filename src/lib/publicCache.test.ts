import { afterEach, expect, test, vi } from "vitest";
import { isPublicJobRead, PublicQueryCache } from "./publicCache";

afterEach(() => vi.useRealTimers());

test("deduplicates concurrent public reads and reuses a short-lived result", async () => {
  vi.useFakeTimers(); vi.setSystemTime(1000);
  const cache = new PublicQueryCache(100);
  const load = vi.fn(async () => ({ title: "Public job" }));
  await Promise.all([cache.get("/jobs", load), cache.get("/jobs", load)]);
  await cache.get("/jobs", load); expect(load).toHaveBeenCalledTimes(1);
  vi.setSystemTime(1101); await cache.get("/jobs", load); expect(load).toHaveBeenCalledTimes(2);
});

test("a recent snapshot remains available during a refresh and clears on writes", async () => {
  vi.useFakeTimers();
  vi.setSystemTime(1_000);
  const cache = new PublicQueryCache(100);
  await cache.get("/jobs", async () => "old");
  vi.setSystemTime(1_101);
  let finish!: (value: string) => void;
  const refresh = cache.get("/jobs", () => new Promise<string>(resolve => { finish = resolve; }));
  await Promise.resolve();
  expect(cache.peek("/jobs", 300)).toBe("old");
  expect(cache.peek("/jobs", 100)).toBeUndefined();
  finish("fresh");
  await refresh;
  expect(cache.peek("/jobs", 300)).toBe("fresh");
  cache.clear();
  expect(cache.peek("/jobs", 300)).toBeUndefined();
});

test("aborting one subscriber does not cancel the other", async () => {
  const cache = new PublicQueryCache(), controller = new AbortController();
  let finish!: (value: string) => void;
  const load = vi.fn(() => new Promise<string>(resolve => { finish = resolve; }));
  const one = cache.get("/jobs", load, controller.signal), two = cache.get("/jobs", load);
  const rejected = expect(one).rejects.toHaveProperty("name", "AbortError");
  await Promise.resolve(); controller.abort(); finish("public");
  await rejected; expect(await two).toBe("public"); expect(load).toHaveBeenCalledTimes(1);
});

test("mutation invalidation prevents an older in-flight response from returning to cache", async () => {
  const cache = new PublicQueryCache();
  let finish!: (value: string) => void;
  const old = cache.get("/jobs", () => new Promise<string>(resolve => { finish = resolve; }));
  await Promise.resolve(); cache.clear(); finish("old"); await old;
  const load = vi.fn(async () => "new"); expect(await cache.get("/jobs", load)).toBe("new"); expect(load).toHaveBeenCalledTimes(1);
});

test("failures are not cached and private endpoints are never eligible", async () => {
  const cache = new PublicQueryCache();
  await expect(cache.get("/jobs", async () => { throw new Error("offline"); })).rejects.toThrow("offline");
  expect(await cache.get("/jobs", async () => "recovered")).toBe("recovered");
  for (const path of ["/me", "/cvs", "/me/saved-jobs", "/jobs/id/analyses", "/jobs/id/applications"]) expect(isPublicJobRead(path)).toBe(false);
  expect(isPublicJobRead("/jobs?q=React")).toBe(true);
  expect(isPublicJobRead("/jobs/id")).toBe(true);
  expect(isPublicJobRead("/jobs/id", "PUT")).toBe(false);
});
