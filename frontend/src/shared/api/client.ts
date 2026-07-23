/* ============================================================================
   API client — the single seam through which every portal request talks to the
   FastAPI backend. It is project-wide BOUNDARY infrastructure, so it lives in
   `@/shared` and carries the cross-cutting context every call needs:

     · Authorization: the in-memory access token (never localStorage; the
       refresh token is an httpOnly cookie the backend manages).
     · credentials: "include" so the refresh cookie rides along.

   Request scoping is NOT carried by this client via headers: the backend derives
   the caller's identity and tenant scope from the *signed JWT claims* (a
   super-admin is platform-wide via the `is_super` claim; a tenant user is bound
   to their company), and where a specific tenant is targeted it travels in the
   request *payload* (e.g. `company_id`), authorized by that claim — never from a
   header (see Api/Deps.py). So routing all traffic through here buys consistent
   auth and error handling; tenant scope is the payload's job, not the client's.
   ========================================================================== */

const BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ??
  "http://localhost:8000/api/v1";

interface ClientState {
  accessToken: string | null;
  /** Registered by AuthProvider: attempt a token refresh, returning the new
   *  access token or null. Used for a single retry on 401. */
  refresh: (() => Promise<string | null>) | null;
  /** Registered by AuthProvider: called when a request is unrecoverably 401. */
  onUnauthorized: (() => void) | null;
}

const state: ClientState = {
  accessToken: null,
  refresh: null,
  onUnauthorized: null,
};

export function setAccessToken(token: string | null): void {
  state.accessToken = token;
}

export function registerAuthHandlers(handlers: {
  refresh: () => Promise<string | null>;
  onUnauthorized: () => void;
}): void {
  state.refresh = handlers.refresh;
  state.onUnauthorized = handlers.onUnauthorized;
}

/* Single-flight refresh. Concurrent 401s (several authed queries expiring at
   once) must NOT each hit /auth/refresh: the backend rotates the refresh cookie
   with reuse detection, so the 2nd..Nth call would present an already-rotated
   token, look like token theft, and revoke the whole session. Coalescing routes
   every concurrent 401 through ONE refresh — one cookie rotation, no false reuse.
   Awaiting a single shared promise is also the queue: no explicit lock needed. */
let refreshInFlight: Promise<string | null> | null = null;

function coalescedRefresh(): Promise<string | null> {
  if (!state.refresh) return Promise.resolve(null);
  if (!refreshInFlight) {
    // Reset on settle (success OR failure) so a LATER expiry can refresh again —
    // this coalesces one cycle, it is not refresh-once-ever.
    refreshInFlight = state.refresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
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
    const newToken = await coalescedRefresh();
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
