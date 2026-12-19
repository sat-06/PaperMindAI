const RAW_BASE = import.meta.env.VITE_API_BASE_URL || "";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "indicresearchmind_token";
const DEFAULT_TIMEOUT_MS = 45_000;
const COLD_START_RETRY_DELAY_MS = 1_500;
const RETRYABLE_HTTP_STATUSES = new Set([502, 503, 504]);

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
  retryOnColdStart?: boolean;
}

export class ApiError extends Error {
  status: number;
  isNetworkError: boolean;
  isTimeout: boolean;

  constructor(
    status: number,
    message: string,
    options?: { isNetworkError?: boolean; isTimeout?: boolean }
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.isNetworkError = Boolean(options?.isNetworkError);
    this.isTimeout = Boolean(options?.isTimeout);
  }
}

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setAuthToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function formatBackendErrorDetail(data: unknown, status: number): string {
  if (typeof data === "object" && data !== null && "detail" in data) {
    const rawDetail = (data as { detail: unknown }).detail;
    if (typeof rawDetail === "string" && rawDetail.trim()) {
      return rawDetail;
    }
    if (Array.isArray(rawDetail) && rawDetail.length > 0) {
      const messages = rawDetail
        .map((item) => {
          if (typeof item === "object" && item !== null && "msg" in item) {
            return String((item as { msg: unknown }).msg);
          }
          return typeof item === "string" ? item : JSON.stringify(item);
        })
        .filter(Boolean);
      if (messages.length > 0) {
        return messages.join("; ");
      }
    }
  }

  if (typeof data === "object" && data !== null && "message" in data) {
    const msg = (data as { message: unknown }).message;
    if (typeof msg === "string" && msg.trim()) {
      return msg;
    }
  }

  if (typeof data === "string" && data.trim()) {
    // Avoid dumping raw HTML proxy error pages into toasts/alerts
    const trimmed = data.trim();
    if (!trimmed.startsWith("<")) {
      return trimmed.slice(0, 300);
    }
  }

  if (status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (status === 413) {
    return "Uploaded file exceeds the maximum allowed size.";
  }
  if (status === 502 || status === 503 || status === 504) {
    return `Backend service is temporarily unavailable (HTTP ${status}). If the Render server was sleeping, please retry in a few seconds.`;
  }
  return `Request failed with status ${status}`;
}

function notifyUnauthorized(message: string): void {
  window.dispatchEvent(new CustomEvent("auth:unauthorized", { detail: { message } }));
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchWithTimeout(
  url: string,
  options: RequestInit,
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;

  const externalSignal = options.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timerId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await fetch(url, {
      ...options,
      signal: controller.signal,
    });
  } catch (err) {
    if (timedOut) {
      throw new ApiError(
        0,
        "Request timed out. The backend may be waking up from a cold start — please wait a moment and try again.",
        { isNetworkError: true, isTimeout: true }
      );
    }
    if (externalSignal?.aborted) {
      throw new ApiError(0, "Request was cancelled.", { isNetworkError: true });
    }
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      throw new ApiError(
        0,
        "You appear to be offline. Please check your internet connection and try again.",
        { isNetworkError: true }
      );
    }
    const rawMsg = err instanceof Error ? err.message : "";
    const detail =
      rawMsg && !/failed to fetch|load failed|networkerror/i.test(rawMsg)
        ? `Network error while contacting server: ${rawMsg}`
        : "Unable to reach the server. It may be waking up from sleep or experiencing a temporary connection drop — please try again in a few seconds.";
    throw new ApiError(0, detail, { isNetworkError: true });
  } finally {
    clearTimeout(timerId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

async function executeWithColdStartRetry(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  allowRetry: boolean
): Promise<Response> {
  const maxAttempts = allowRetry ? 2 : 1;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const response = await fetchWithTimeout(url, init, timeoutMs);
      if (attempt < maxAttempts && RETRYABLE_HTTP_STATUSES.has(response.status)) {
        await sleep(COLD_START_RETRY_DELAY_MS);
        continue;
      }
      return response;
    } catch (err) {
      if (
        attempt < maxAttempts &&
        err instanceof ApiError &&
        err.isNetworkError &&
        !init.signal?.aborted
      ) {
        await sleep(COLD_START_RETRY_DELAY_MS);
        continue;
      }
      throw err;
    }
  }
  throw new ApiError(0, "Unable to reach the server.", { isNetworkError: true });
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, retryOnColdStart, ...fetchOptions } = options;
  const method = (fetchOptions.method || "GET").toUpperCase();
  const allowRetry = retryOnColdStart ?? method === "GET";

  const token = getAuthToken();
  const headers = new Headers(fetchOptions.headers || {});

  if (!(fetchOptions.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await executeWithColdStartRetry(
    `${API_BASE_URL}${path}`,
    { ...fetchOptions, headers },
    timeoutMs,
    allowRetry
  );

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!response.ok) {
    const detail = formatBackendErrorDetail(data, response.status);
    if (response.status === 401) {
      notifyUnauthorized(detail);
    }
    throw new ApiError(response.status, detail);
  }

  return data as T;
}

export async function apiDownloadBlob(
  path: string,
  options: ApiRequestOptions = {}
): Promise<Blob> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, retryOnColdStart = true, ...fetchOptions } = options;
  const token = getAuthToken();
  const headers = new Headers(fetchOptions.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await executeWithColdStartRetry(
    `${API_BASE_URL}${path}`,
    { ...fetchOptions, headers },
    timeoutMs,
    retryOnColdStart
  );

  if (!response.ok) {
    let data: unknown = null;
    try {
      const text = await response.text();
      if (text) {
        try {
          data = JSON.parse(text);
        } catch {
          data = text;
        }
      }
    } catch {
      // ignore body read errors
    }
    const message = formatBackendErrorDetail(data, response.status);
    if (response.status === 401) {
      notifyUnauthorized(message);
    }
    throw new ApiError(response.status, message);
  }

  return response.blob();
}
