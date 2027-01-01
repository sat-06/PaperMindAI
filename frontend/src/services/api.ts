const RAW_BASE = import.meta.env.VITE_API_BASE_URL || "";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "indicresearchmind_token";
const VISITOR_ID_STORAGE_KEY = "papermind_visitor_id";
const VISITOR_SECRET_STORAGE_KEY = "papermind_visitor_secret";

export const TIMEOUTS = {
  HEALTH_CHECK: 8_000,
  AUTH: 20_000,
  DEFAULT: 25_000,
  LONG_RUNNING: 75_000,
} as const;

const HEALTH_CACHE_TTL_MS = 45_000;
const COLD_START_MAX_WAIT_MS = 75_000;
const COLD_START_SLOW_THRESHOLD_MS = 15_000;
const COLD_START_INITIAL_DELAY_MS = 1_500;
const COLD_START_MAX_DELAY_MS = 8_000;
const IDEMPOTENT_RETRY_DELAY_MS = 1_200;
const RETRYABLE_HTTP_STATUSES = new Set([502, 503, 504]);
const IDEMPOTENT_METHODS = new Set(["GET", "HEAD"]);

export type BackendPhase = "idle" | "waking" | "slow" | "ready" | "error";

export interface BackendStatusState {
  phase: BackendPhase;
  message: string;
}

type BackendStatusListener = (state: BackendStatusState) => void;

let currentBackendStatus: BackendStatusState = { phase: "idle", message: "" };
const statusListeners = new Set<BackendStatusListener>();
let lastHealthyAt = 0;
let activeWakePromise: Promise<void> | null = null;

function setBackendStatus(phase: BackendPhase, message = ""): void {
  if (
    currentBackendStatus.phase === phase &&
    currentBackendStatus.message === message
  ) {
    return;
  }
  currentBackendStatus = { phase, message };
  for (const listener of statusListeners) {
    listener(currentBackendStatus);
  }
}

export function getBackendStatus(): BackendStatusState {
  return currentBackendStatus;
}

export function subscribeBackendStatus(listener: BackendStatusListener): () => void {
  statusListeners.add(listener);
  listener(currentBackendStatus);
  return () => {
    statusListeners.delete(listener);
  };
}

export function resetBackendHealthCache(): void {
  lastHealthyAt = 0;
  activeWakePromise = null;
  setBackendStatus("idle", "");
}

function generateUuidV4(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < 16; i++) bytes[i] = Math.floor(Math.random() * 256);
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function generateRandomSecret(): string {
  const bytes = new Uint8Array(32);
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < 32; i++) bytes[i] = Math.floor(Math.random() * 256);
  }
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

// Fail closed so a blocked store cannot silently switch the visitor workspace.
function withStorage<T>(operation: (storage: Storage) => T): T {
  try {
    return operation(localStorage);
  } catch {
    throw new Error("Cannot access visitor storage. Allow site storage or free up space, then reload.");
  }
}

export function getOrCreateVisitorIdentity(): {
  visitorId: string;
  visitorSecret: string;
} {
  let visitorId = withStorage((storage) => storage.getItem(VISITOR_ID_STORAGE_KEY));
  let visitorSecret = withStorage((storage) => storage.getItem(VISITOR_SECRET_STORAGE_KEY));

  if (!visitorId || visitorId.length < 32) {
    visitorId = generateUuidV4();
    withStorage((storage) => storage.setItem(VISITOR_ID_STORAGE_KEY, visitorId!));
  }
  if (!visitorSecret || visitorSecret.length < 32) {
    visitorSecret = generateRandomSecret();
    withStorage((storage) => storage.setItem(VISITOR_SECRET_STORAGE_KEY, visitorSecret!));
  }
  return { visitorId, visitorSecret };
}

export function getVisitorId(): string {
  return getOrCreateVisitorIdentity().visitorId;
}

export function resetVisitorIdentity(): {
  visitorId: string;
  visitorSecret: string;
} {
  withStorage((storage) => storage.removeItem(TOKEN_STORAGE_KEY));
  withStorage((storage) => storage.removeItem(VISITOR_ID_STORAGE_KEY));
  withStorage((storage) => storage.removeItem(VISITOR_SECRET_STORAGE_KEY));
  return getOrCreateVisitorIdentity();
}

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
  retryOnColdStart?: boolean;
}

export class ApiError extends Error {
  status: number;
  isNetworkError: boolean;
  isTimeout: boolean;
  isAborted: boolean;

  constructor(
    status: number,
    message: string,
    options?: { isNetworkError?: boolean; isTimeout?: boolean; isAborted?: boolean }
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.isNetworkError = Boolean(options?.isNetworkError);
    this.isTimeout = Boolean(options?.isTimeout);
    this.isAborted = Boolean(options?.isAborted);
  }
}

export function getAuthToken(): string | null {
  return withStorage((storage) => storage.getItem(TOKEN_STORAGE_KEY));
}

export function setAuthToken(token: string | null): void {
  if (token) {
    withStorage((storage) => storage.setItem(TOKEN_STORAGE_KEY, token));
  } else {
    withStorage((storage) => storage.removeItem(TOKEN_STORAGE_KEY));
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
    const trimmed = data.trim();
    if (!trimmed.startsWith("<")) {
      return trimmed.slice(0, 300);
    }
  }

  if (status === 401) {
    return "Your visitor session expired and will refresh automatically.";
  }
  if (status === 413) {
    return "Uploaded file exceeds the maximum allowed size.";
  }
  if (status === 502 || status === 503 || status === 504) {
    return `Backend service is temporarily unavailable (HTTP ${status}). If the server was sleeping, please retry in a few seconds.`;
  }
  return `Request failed with status ${status}`;
}

function notifyUnauthorized(message: string): void {
  window.dispatchEvent(new CustomEvent("auth:unauthorized", { detail: { message } }));
}

function sleepWithSignal(ms: number, signal?: AbortSignal): Promise<void> {
  if (ms <= 0) return Promise.resolve();
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(
        new ApiError(0, "Request was cancelled.", {
          isNetworkError: true,
          isAborted: true,
        })
      );
      return;
    }

    const onAbort = () => {
      clearTimeout(timer);
      reject(
        new ApiError(0, "Request was cancelled.", {
          isNetworkError: true,
          isAborted: true,
        })
      );
    };

    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);

    signal?.addEventListener("abort", onAbort, { once: true });
  });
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
      throw new ApiError(0, "Request was cancelled.", {
        isNetworkError: true,
        isAborted: true,
      });
    }
    externalSignal.addEventListener("abort", onExternalAbort, { once: true });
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
      throw new ApiError(0, "Request was cancelled.", {
        isNetworkError: true,
        isAborted: true,
      });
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

export async function probeBackendReadiness(
  timeoutMs: number = TIMEOUTS.HEALTH_CHECK
): Promise<boolean> {
  try {
    let response = await fetchWithTimeout(
      `${API_BASE_URL}/api/health/ready`,
      { method: "GET" },
      timeoutMs
    );
    if (response.status === 404) {
      response = await fetchWithTimeout(
        `${API_BASE_URL}/api/health`,
        { method: "GET" },
        timeoutMs
      );
    }
    if (!response.ok) {
      setBackendStatus("error", "Backend temporarily unavailable");
      return false;
    }
    try {
      const payload = (await response.json()) as {
        status?: string;
        database_connected?: boolean;
      };
      if (payload?.database_connected === false || payload?.status === "degraded") {
        setBackendStatus("error", "Backend temporarily unavailable");
        return false;
      }
    } catch {
      // Non-JSON 200 response still indicates server is reachable
    }
    lastHealthyAt = Date.now();
    setBackendStatus("ready", "");
    return true;
  } catch (err) {
    if (err instanceof ApiError && err.isAborted) {
      throw err;
    }
    setBackendStatus("error", "Backend temporarily unavailable");
    return false;
  }
}

/**
 * Verify backend readiness before live AI operations, waking sleeping Render Free
 * instances with controlled exponential backoff up to maxWaitMs.
 */
export async function ensureBackendReady(options?: {
  signal?: AbortSignal;
  maxWaitMs?: number;
  forceCheck?: boolean;
}): Promise<void> {
  const signal = options?.signal;
  if (signal?.aborted) {
    throw new ApiError(0, "Request was cancelled.", {
      isNetworkError: true,
      isAborted: true,
    });
  }

  if (!options?.forceCheck && Date.now() - lastHealthyAt < HEALTH_CACHE_TTL_MS) {
    return;
  }

  if (activeWakePromise) {
    if (!signal) {
      return activeWakePromise;
    }
    await Promise.race([
      activeWakePromise,
      new Promise<never>((_, reject) => {
        signal.addEventListener(
          "abort",
          () =>
            reject(
              new ApiError(0, "Request was cancelled.", {
                isNetworkError: true,
                isAborted: true,
              })
            ),
          { once: true }
        );
      }),
    ]);
    return;
  }

  const maxWaitMs = options?.maxWaitMs ?? COLD_START_MAX_WAIT_MS;
  const startedAt = Date.now();

  activeWakePromise = (async () => {
    let attempt = 0;
    while (true) {
      const elapsed = Date.now() - startedAt;
      const remaining = maxWaitMs - elapsed;
      if (remaining <= 0) {
        setBackendStatus(
          "error",
          "Backend temporarily unavailable — taking longer than expected."
        );
        throw new ApiError(
          0,
          "Backend is taking longer than expected and is temporarily unavailable. Demo mode remains active.",
          { isNetworkError: true, isTimeout: true }
        );
      }

      if (attempt > 0) {
        if (elapsed >= COLD_START_SLOW_THRESHOLD_MS) {
          setBackendStatus(
            "slow",
            "Backend is taking longer than expected. Waiting for the server to finish starting..."
          );
        } else {
          setBackendStatus("waking", "Waking up backend...");
        }
      }

      const probeTimeout = Math.min(TIMEOUTS.HEALTH_CHECK, remaining);
      const ready = await probeBackendReadiness(probeTimeout);
      if (ready) {
        lastHealthyAt = Date.now();
        setBackendStatus("ready", "");
        return;
      }

      const postProbeElapsed = Date.now() - startedAt;
      const postProbeRemaining = maxWaitMs - postProbeElapsed;
      if (postProbeRemaining <= 0) {
        setBackendStatus(
          "error",
          "Backend temporarily unavailable — taking longer than expected."
        );
        throw new ApiError(
          0,
          "Backend is taking longer than expected and is temporarily unavailable. Demo mode remains active.",
          { isNetworkError: true, isTimeout: true }
        );
      }

      if (postProbeElapsed >= COLD_START_SLOW_THRESHOLD_MS) {
        setBackendStatus(
          "slow",
          "Backend is taking longer than expected. Waiting for the server to finish starting..."
        );
      } else {
        setBackendStatus("waking", "Waking up backend...");
      }

      const backoffMs = Math.min(
        Math.round(COLD_START_INITIAL_DELAY_MS * Math.pow(1.6, attempt)),
        COLD_START_MAX_DELAY_MS,
        postProbeRemaining
      );
      attempt += 1;
      await sleepWithSignal(backoffMs);
    }
  })().finally(() => {
    activeWakePromise = null;
  });

  if (!signal) {
    return activeWakePromise;
  }

  await Promise.race([
    activeWakePromise,
    new Promise<never>((_, reject) => {
      signal.addEventListener(
        "abort",
        () =>
          reject(
            new ApiError(0, "Request was cancelled.", {
              isNetworkError: true,
              isAborted: true,
            })
          ),
        { once: true }
      );
    }),
  ]);
}

async function executeRequest(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  allowIdempotentRetry: boolean
): Promise<Response> {
  const maxAttempts = allowIdempotentRetry ? 2 : 1;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const response = await fetchWithTimeout(url, init, timeoutMs);
      if (attempt < maxAttempts && RETRYABLE_HTTP_STATUSES.has(response.status)) {
        await sleepWithSignal(IDEMPOTENT_RETRY_DELAY_MS, init.signal ?? undefined);
        continue;
      }
      return response;
    } catch (err) {
      if (
        attempt < maxAttempts &&
        err instanceof ApiError &&
        err.isNetworkError &&
        !err.isAborted &&
        !init.signal?.aborted
      ) {
        await sleepWithSignal(IDEMPOTENT_RETRY_DELAY_MS, init.signal ?? undefined);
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
  const { timeoutMs = TIMEOUTS.DEFAULT, retryOnColdStart, ...fetchOptions } = options;
  const method = (fetchOptions.method || "GET").toUpperCase();
  const isIdempotent = IDEMPOTENT_METHODS.has(method);
  // Never automatically retry non-idempotent requests (POST/PUT/PATCH/DELETE)
  const allowRetry = isIdempotent && (retryOnColdStart ?? true);

  const token = getAuthToken();
  const { visitorId } = getOrCreateVisitorIdentity();
  const headers = new Headers(fetchOptions.headers || {});

  if (!(fetchOptions.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("X-Visitor-Id", visitorId);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await executeRequest(
    `${API_BASE_URL}${path}`,
    { ...fetchOptions, headers },
    timeoutMs,
    allowRetry
  );

  lastHealthyAt = Date.now();
  if (currentBackendStatus.phase !== "idle" && currentBackendStatus.phase !== "ready") {
    setBackendStatus("ready", "");
  }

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
  const {
    timeoutMs = TIMEOUTS.LONG_RUNNING,
    retryOnColdStart = true,
    ...fetchOptions
  } = options;
  const method = (fetchOptions.method || "GET").toUpperCase();
  const allowRetry = IDEMPOTENT_METHODS.has(method) && retryOnColdStart;

  const token = getAuthToken();
  const { visitorId } = getOrCreateVisitorIdentity();
  const headers = new Headers(fetchOptions.headers || {});
  headers.set("X-Visitor-Id", visitorId);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await executeRequest(
    `${API_BASE_URL}${path}`,
    { ...fetchOptions, headers },
    timeoutMs,
    allowRetry
  );

  lastHealthyAt = Date.now();
  if (currentBackendStatus.phase !== "idle" && currentBackendStatus.phase !== "ready") {
    setBackendStatus("ready", "");
  }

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
