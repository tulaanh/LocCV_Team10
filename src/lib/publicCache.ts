// Short-lived public job data only. No sessions, CVs or private account data.
type PublicQueryEntry = {
  promise: Promise<unknown>;
  expires: number;
  snapshot?: { value: unknown; loadedAt: number };
};

export class PublicQueryCache {
  private entries = new Map<string, PublicQueryEntry>();
  constructor(private ttl = 15_000, private capacity = 40) {}
  clear() { this.entries.clear(); }

  peek<T>(key: string, maxAge: number): T | undefined {
    const snapshot = this.entries.get(key)?.snapshot;
    if (snapshot && Date.now() - snapshot.loadedAt < maxAge) return snapshot.value as T;
  }

  get<T>(key: string, load: () => Promise<T>, signal?: AbortSignal | null): Promise<T> {
    if (signal?.aborted) return Promise.reject(new DOMException("Request aborted", "AbortError"));
    let entry = this.entries.get(key);
    if (!entry || entry.expires <= Date.now()) {
      if (!entry && this.entries.size >= this.capacity) this.entries.delete(this.entries.keys().next().value!);
      const next: PublicQueryEntry = {
        promise: Promise.resolve().then(load),
        expires: Infinity,
        snapshot: entry?.snapshot,
      };
      entry = next;
      this.entries.set(key, next);
      next.promise.then(value => {
        if (this.entries.get(key) !== next) return;
        const loadedAt = Date.now();
        next.snapshot = { value, loadedAt };
        next.expires = loadedAt + this.ttl;
      }, () => {
        if (this.entries.get(key) === next) this.entries.delete(key);
      });
    }
    const promise = entry.promise as Promise<T>;
    if (!signal) return promise;
    // Unmounting one subscriber must not cancel the shared request for another.
    return new Promise<T>((resolve, reject) => {
      const abort = () => { signal.removeEventListener("abort", abort); reject(new DOMException("Request aborted", "AbortError")); };
      signal.addEventListener("abort", abort, { once: true });
      promise.then(value => { signal.removeEventListener("abort", abort); if (!signal.aborted) resolve(value); }, error => { signal.removeEventListener("abort", abort); reject(error); });
    });
  }
}

export const isPublicJobRead = (path: string, method = "GET") => method.toUpperCase() === "GET" && /^\/jobs(?:\/[^/?]+)?(?:\?[^#]*)?$/.test(path);
