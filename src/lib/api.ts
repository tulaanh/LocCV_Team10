import type { SupabaseClient } from "@supabase/supabase-js";
import { isPublicJobRead, PublicQueryCache } from "./publicCache";
const publicJobs = new PublicQueryCache();

type Config = {
  configured: boolean;
  supabaseUrl: string;
  supabaseAnonKey: string;
  aiService: string;
  aiEnabled: boolean;
  recommendationsEnabled: boolean;
};
let clientPromise: Promise<SupabaseClient | null> | undefined;
let configPromise: Promise<Config> | undefined;

export function publicConfig() {
  if (!configPromise)
    configPromise = fetch("/api/config").then(async response => {
      if (!response.ok) throw new Error("Không tải được cấu hình website. Vui lòng thử lại.");
      return await response.json() as Config;
    }).catch(error => {configPromise = undefined; throw error;});
  return configPromise;
}

export function authClient() {
  if (!clientPromise)
    clientPromise = publicConfig()
      .then(async (config) => {
        if (!config.configured) return null;
        const { createClient } = await import("@supabase/supabase-js");
        return createClient(config.supabaseUrl, config.supabaseAnonKey);
      })
      .catch((error) => {
        clientPromise = undefined;
        throw error;
      });
  return clientPromise;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function responseFor(path: string, init: RequestInit = {}) {
  if (init.signal?.aborted) throw new DOMException("Request aborted", "AbortError");
  const client = isPublicJobRead(path, init.method) ? null : await authClient();
  if (init.signal?.aborted) throw new DOMException("Request aborted", "AbortError");
  const { data } = client
    ? await client.auth.getSession()
    : { data: { session: null } };
  const headers = new Headers(init.headers);
  if (data.session)
    headers.set("Authorization", `Bearer ${data.session.access_token}`);
  if (init.body && !(init.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (!response.ok) {
    if (response.status === 401 && client && data.session) {
      try {
        const { data: current } = await client.auth.getSession();
        if (current.session?.access_token === data.session.access_token) {
          await client.auth.signOut({ scope: "local" });
        }
      } catch {
        // Keep the original response available if session cleanup encounters an error.
      }
    }
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail
              .map(
                (item: { loc?: string[]; msg: string }) =>
                  `${item.loc?.slice(1).join(".")}: ${item.msg}`,
              )
              .join("; ")
          : `Yêu cầu thất bại (${response.status}). Vui lòng thử lại.`;
    throw new ApiError(response.status, message);
  }
  return response;
}

export function cachedPublicJob<T>(path: string): T | undefined {
  if (isPublicJobRead(path)) return publicJobs.peek<T>(path, 60_000);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (isPublicJobRead(path, init.method)) {
    return publicJobs.get(path, async () => (await responseFor(path, { ...init, signal: undefined })).json(), init.signal);
  }
  const response = await responseFor(path, init);
  if ((init.method || "GET").toUpperCase() !== "GET") publicJobs.clear();
  return response.json();
}
export const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});
export async function downloadCV(id: string) {
  const response = await responseFor(`/cvs/${id}/download`);
  if (response.headers.get("Content-Type")?.startsWith("text/plain")) {
    downloadBlob(await response.blob(), "CV-van-ban.txt");
  } else {
    const { url } = await response.json() as { url: string };
    window.location.assign(url);
  }
}
export async function downloadCSV(jobId: string) {
  const response = await responseFor(`/jobs/${jobId}/results.csv`);
  downloadBlob(await response.blob(), "loccv-results.csv");
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
