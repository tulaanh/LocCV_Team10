import { createClient, type SupabaseClient } from "@supabase/supabase-js";

type Config = {
  configured: boolean;
  supabaseUrl: string;
  supabaseAnonKey: string;
  aiService: string;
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
      .then((config) => {
        return config.configured
          ? createClient(config.supabaseUrl, config.supabaseAnonKey)
          : null;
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
  const client = await authClient();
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

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  return (await responseFor(path, init)).json();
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
