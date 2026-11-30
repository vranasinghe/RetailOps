export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const CSRF_KEY = "retailops.csrf";

export function readCsrf(): string | null {
  if (typeof sessionStorage === "undefined") return null;
  return sessionStorage.getItem(CSRF_KEY);
}

export function storeCsrf(token: string): void {
  sessionStorage.setItem(CSRF_KEY, token);
}

export function clearCsrf(): void {
  sessionStorage.removeItem(CSRF_KEY);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const method = (init.method ?? "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const token = readCsrf();
    if (token) headers.set("x-csrf-token", token);
    if (init.body && !headers.has("content-type")) {
      headers.set("content-type", "application/json");
    }
  }
  const response = await fetch(path, { ...init, headers, credentials: "include" });
  const text = await response.text();
  let payload: unknown = {};
  if (text) {
    try {
      payload = JSON.parse(text) as unknown;
    } catch {
      payload = { detail: text };
    }
  }
  if (!response.ok) {
    const detail = (payload as { detail?: unknown }).detail;
    const code =
      typeof detail === "object" && detail !== null && "code" in detail
        ? String((detail as { code: unknown }).code)
        : "http_error";
    const message =
      typeof detail === "object" && detail !== null && "detail" in detail
        ? String((detail as { detail: unknown }).detail)
        : typeof detail === "string"
          ? detail
          : response.statusText;
    throw new ApiError(response.status, code, message);
  }
  return payload as T;
}
