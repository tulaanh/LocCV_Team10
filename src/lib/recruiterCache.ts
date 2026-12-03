// Kept only while the recruiter workspace is mounted; never persisted to storage.
export class RecruiterCache {
  private entries = new Map<string, { value: unknown; expires: number }>();
  private generation = 0;

  currentGeneration() { return this.generation; }
  get<T>(key: string): T | null {
    const entry = this.entries.get(key);
    if (!entry) return null;
    if (entry.expires <= Date.now()) { this.entries.delete(key); return null; }
    return entry.value as T;
  }
  set<T>(key: string, value: T, generation: number) {
    if (generation !== this.generation) return;
    this.entries.delete(key);
    if (this.entries.size >= 30) this.entries.delete(this.entries.keys().next().value!);
    this.entries.set(key, { value, expires: Date.now() + 15_000 });
  }
  clear() { this.generation++; this.entries.clear(); }
}
