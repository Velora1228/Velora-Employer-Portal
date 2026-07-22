/* ============================================================================
   Admin API client — the single seam through which every admin request talks
   to the FastAPI backend. It is a BOUNDARY piece (shell infrastructure), so it
   lives in `shared/` and carries the cross-cutting context every call needs:

     · Authorization: the in-memory super-admin access token (never localStorage;
       the refresh token is an httpOnly cookie the backend manages).
     · credentials: "include" so the refresh cookie rides along.
     · X-Target-Company: the tenant a super-admin is acting on, when set. In
       Slice 0 nothing sets it (platform-wide only); the hook exists so Slice 1+
       cross-tenant reads/writes and their audit trail attach it consistently.

   Auth actor identity is NOT sent from here — the backend derives it from the
   JWT, so every audited mutation is attributed correctly simply by going
   through this client. That is the whole point of routing all traffic through
   one place: consistent auth, tenant, and error handling for free.
   ========================================================================== */

const BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ??
  "http://localhost:8000/api/v1";

/** Header the backend reads to let a super-admin act on a specific tenant.
 *  Confirm the exact name against Api/Deps.py before the first cross-tenant
 *  call in Slice 1; isolated here so it changes in one place. */
const TARGET_COMPANY_HEADER = "X-Target-Company";

interface ClientState {
  accessToken: string | null;
  targetCompanyId: string | null;
  /** Registered by AuthProvider: attempt a token refresh, returning the new
   *  access token or null. Used for a single retry on 401. */
  refresh: (() => Promise<string | null>) | null;
  /** Registered by AuthProvider: called when a request is unrecoverably 401. */
  onUnauthorized: (() => void) | null;
}

const state: ClientState = {
  accessToken: null,
  targetCompanyId: null,
  refresh: null,
  onUnauthorized: null,
};

export function setAccessToken(token: string | null): void {
  state.accessToken = token;
}

export function setTargetCompany(companyId: string | null): void {
  state.targetCompanyId = companyId;
}

export function registerAuthHandlers(handlers: {
  refresh: () => Promise<string | null>;
  onUnauthorized: () => void;
}): void {
  state.refresh = handlers.refresh;
  state.onUnauthorized = handlers.onUnauthorized;
}

/** Normalized error every admin surface can render and every hook can trust. */
export class ApiError extends Error {
  readonly status: number;
  readonly payload: unknown;
  constructor(status: number, message: string, payload: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  /** Skip the bearer token — used only by the login/refresh calls themselves. */
  anonymous?: boolean;
  /** Internal: prevents infinite refresh recursion. */
  _isRetry?: boolean;
  signal?: AbortSignal;
}

function buildHeaders(opts: RequestOptions): Headers {
  const headers = new Headers();
  if (opts.body !== undefined) headers.set("Content-Type", "application/json");
  if (!opts.anonymous && state.accessToken) {
    headers.set("Authorization", `Bearer ${state.accessToken}`);
  }
  if (state.targetCompanyId) {
    headers.set(TARGET_COMPANY_HEADER, state.targetCompanyId);
  }
  return headers;
}

async function parse(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function messageFrom(payload: unknown, status: number): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return `Request failed (${status})`;
}

export async function apiFetch<T>(
  path: string,
  opts: RequestOptions = {},
): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: opts.method ?? "GET",
    headers: buildHeaders(opts),
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    credentials: "include",
    signal: opts.signal,
  });

  // One transparent refresh-and-retry on an expired access token.
  if (
    res.status === 401 &&
    !opts.anonymous &&
    !opts._isRetry &&
    state.refresh
  ) {
    const newToken = await state.refresh();
    if (newToken) {
      return apiFetch<T>(path, { ...opts, _isRetry: true });
    }
    state.onUnauthorized?.();
  }

  const payload = await parse(res);
  if (!res.ok) {
    if (res.status === 401 && !opts.anonymous) state.onUnauthorized?.();
    throw new ApiError(res.status, messageFrom(payload, res.status), payload);
  }
  return payload as T;
}
