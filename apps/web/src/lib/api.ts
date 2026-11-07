/** API client NexCloud (Phase 7).
 *
 * Semua data berasal dari backend FastAPI yang nyata (lihat
 * apps/api/app/api/routes/). Tidak ada data hardcode, tidak ada mock
 * di UI produksi: mock hanya ada di test (fetch di-stub di sana).
 *
 * Base URL: VITE_API_BASE_URL kalau diset (production), kalau tidak
 * maka string kosong sehingga request memakai origin yang sama: di
 * dev Vite mem-proxy /api ke backend FastAPI (lihat vite.config.ts).
 */

const BASE = import.meta.env.VITE_API_BASE_URL ?? "";

/** Error dari API: membawa status HTTP + pesan detail backend. */
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Handler yang dipanggil saat API menjawab 401 (sesi habis /
 * tidak valid). Didaftarkan oleh shell App agar seluruh halaman
 * kembali ke layar login tanpa masing-masing komponen harus
 * menangani 401 sendiri. */
let unauthorizedHandler: (() => void) | null = null;

export function onUnauthorized(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

/** Nilai cookie `nexcloud_csrf` (double-submit, Phase 8). */
export function getCsrfToken(): string | null {
  const match = document.cookie.match(/(?:^|;\s*)nexcloud_csrf=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : null;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    ...(init?.headers as Record<string, string> | undefined),
  };
  // State-changing requests mengirim token CSRF (Phase 8); GET
  // tidak membutuhkannya.
  const method = (init?.method ?? "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    const csrf = getCsrfToken();
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  const res = await fetch(`${BASE}${path}`, {
    // Cookie sesi harus ikut: tanpa ini login tidak bertahan
    // antar request (dan tidak bekerja lintas origin ke backend).
    credentials: "include",
    ...init,
    headers,
  });
  if (!res.ok) {
    if (res.status === 401) unauthorizedHandler?.();
    let detail = `HTTP ${res.status} dari ${path}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string" && body.detail) {
        detail = body.detail;
      }
    } catch {
      // Badan error bukan JSON: pakai pesan default di atas.
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

function query(params: Record<string, string | number | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") qs.set(key, String(value));
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

// -- system -------------------------------------------------------------

export type Health = {
  status: "ok" | "degraded";
  service: string;
  version: string;
  phase: number;
  database: { connected: boolean; schema_version?: number; error?: string };
  providers?: {
    provider_id: string;
    status: string;
    last_checked_at: string | null;
  }[];
  timestamp: string;
};

export type ProviderSummary = {
  id: string;
  type: string;
  name: string;
  status: string;
  message: string;
  capabilities: Record<string, boolean | number | null>;
};

export type Capabilities = {
  phase: number;
  providers: ProviderSummary[];
  features: Record<string, boolean>;
  not_implemented: string[];
};

export type ProviderAvailabilitySummary = {
  provider_id: string;
  status: string;
  last_health_check: string | null;
  last_seen_online: string | null;
  last_successful_scan: string | null;
  files_total: number;
  files_fresh: number;
  files_stale: number;
  files_available: number;
  files_offline: number;
  files_missing: number;
  files_unknown_freshness?: number;
  files_unverified?: number;
  folders_total?: number;
};

export type MetadataStatus = {
  files_total: number;
  files_fresh: number;
  files_stale: number;
  files_unknown_freshness: number;
  files_available: number;
  files_offline: number;
  files_missing: number;
  files_unverified: number;
  providers: ProviderAvailabilitySummary[];
};

export const fetchHealth = () => requestJson<Health>("/api/v1/system/health");
export const fetchCapabilities = () =>
  requestJson<Capabilities>("/api/v1/system/capabilities");
export const fetchMetadataStatus = () =>
  requestJson<MetadataStatus>("/api/v1/system/metadata-status");

// -- providers ----------------------------------------------------------

export type ProviderView = {
  id: string;
  name: string;
  type: string;
  remote_name: string | null;
  status: string;
  message?: string;
  enabled: boolean;
  last_health_check: string | null;
  last_seen_online: string | null;
  last_successful_scan: string | null;
  total_bytes: number | null;
  used_bytes: number | null;
  free_bytes: number | null;
  quota_status: string | null;
  priority: number;
  last_checked_at?: string | null;
  capabilities?: Record<string, boolean | number | null>;
};

export const fetchProviders = () =>
  requestJson<{ providers: ProviderView[] }>("/api/v1/providers");
export const fetchProvider = (id: string) =>
  requestJson<ProviderView>(`/api/v1/providers/${encodeURIComponent(id)}`);
export const fetchProviderAvailability = (id: string) =>
  requestJson<ProviderAvailabilitySummary & { as_of?: string | null }>(
    `/api/v1/providers/${encodeURIComponent(id)}/availability`,
  );
export const postProviderHealthCheck = (id: string) =>
  requestJson<Record<string, unknown>>(
    `/api/v1/providers/${encodeURIComponent(id)}/health-check`,
    { method: "POST" },
  );
export const postProviderReconcile = (id: string) =>
  requestJson<Record<string, unknown>>(
    `/api/v1/providers/${encodeURIComponent(id)}/reconcile`,
    { method: "POST" },
  );

export type ConnectProviderPayload = {
  type: "mega" | "telegram" | "gdrive" | "webdav";
  name: string;
  email?: string;
  password?: string;
  bot_token?: string;
  chat_id?: string;
  client_id?: string;
  client_secret?: string;
  refresh_token?: string;
  access_token?: string;
  url?: string;
  username?: string;
};

export const connectProvider = (payload: ConnectProviderPayload) =>
  requestJson<ProviderView>("/api/v1/providers/connect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const disconnectProvider = (providerId: string) =>
  requestJson<{ deleted: boolean; provider_id: string }>(
    `/api/v1/providers/${encodeURIComponent(providerId)}`,
    { method: "DELETE" },
  );

// -- files --------------------------------------------------------------

export type FileItem = {
  id: string;
  provider_id: string;
  provider_object_id: string;
  parent_id: string | null;
  name: string;
  path: string;
  mime_type: string | null;
  size_bytes: number;
  checksum: string | null;
  modified_at: string;
  indexed_at: string;
  metadata_freshness: "fresh" | "stale" | "unknown";
  availability_status:
    | "available"
    | "offline"
    | "unverified"
    | "missing"
    | "pending";
  is_starred: boolean;
  deleted_at: string | null;
  provider_status?: string;
};

export type FolderItem = {
  id: string;
  provider_id: string;
  provider_folder_id: string | null;
  name: string;
  parent_id: string | null;
  path: string;
};

export type FilesList = {
  items: FileItem[];
  folders: FolderItem[];
  total: number;
  limit: number;
  offset: number;
  provider_id: string | null;
  folder_id: string | null;
  providers: ProviderAvailabilitySummary[];
};

export type ListFilesParams = {
  providerId?: string;
  folderId?: string;
  search?: string;
  limit?: number;
  offset?: number;
};

export const fetchFiles = (params: ListFilesParams = {}) =>
  requestJson<FilesList>(
    `/api/v1/files${query({
      provider_id: params.providerId,
      folder_id: params.folderId,
      search: params.search,
      limit: params.limit,
      offset: params.offset,
    })}`,
  );

export const fetchFile = (id: string) =>
  requestJson<FileItem>(`/api/v1/files/${encodeURIComponent(id)}`);

export async function uploadFile(args: {
  file: globalThis.File;
  path: string;
  providerId?: string;
}): Promise<FileItem> {
  const form = new FormData();
  form.append("file", args.file);
  form.append("path", args.path);
  if (args.providerId) form.append("provider_id", args.providerId);
  return requestJson<FileItem>("/api/v1/files/upload", {
    method: "POST",
    body: form,
  });
}

export async function downloadFile(id: string, filename: string): Promise<void> {
  const res = await fetch(
    `${BASE}/api/v1/files/${encodeURIComponent(id)}/download`,
    { credentials: "include" },
  );
  if (!res.ok) {
    if (res.status === 401) unauthorizedHandler?.();
    let detail = `HTTP ${res.status} saat mengunduh`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string" && body.detail) detail = body.detail;
    } catch {
      // Bukan JSON: pakai pesan default.
    }
    throw new ApiError(res.status, detail);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const createFolder = (providerId: string, path: string) =>
  requestJson<FolderItem>("/api/v1/files/folders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider_id: providerId, path }),
  });

export const renameFile = (id: string, name: string) =>
  requestJson<FileItem>(`/api/v1/files/${encodeURIComponent(id)}/rename`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });

export const copyFile = (
  id: string,
  destinationProviderId: string,
  destinationPath: string,
) =>
  requestJson<FileItem>(`/api/v1/files/${encodeURIComponent(id)}/copy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      destination_provider_id: destinationProviderId,
      destination_path: destinationPath,
    }),
  });

export const moveFile = (
  id: string,
  destinationProviderId: string,
  destinationPath: string,
) =>
  requestJson<FileItem>(`/api/v1/files/${encodeURIComponent(id)}/move`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      destination_provider_id: destinationProviderId,
      destination_path: destinationPath,
    }),
  });

export const deleteFile = (id: string) =>
  requestJson<{ id: string; deleted: boolean; deleted_at: string | null }>(
    `/api/v1/files/${encodeURIComponent(id)}?confirm=true`,
    { method: "DELETE" },
  );

// -- search -------------------------------------------------------------

export type SearchResponse = {
  query: string;
  provider_id: string | null;
  count: number;
  results: FileItem[];
  providers: ProviderAvailabilitySummary[];
};

export type ScanReport = {
  provider_id: string;
  status: string;
  files_seen: number;
  files_new: number;
  files_updated: number;
  files_missing: number;
  folders_seen: number;
  errors: string[];
  skipped_offline?: boolean;
  reconnected?: boolean;
};

export const searchFiles = (q: string, providerId?: string) =>
  requestJson<SearchResponse>(
    `/api/v1/search${query({ q, provider_id: providerId })}`,
  );

export const reindex = (providerId?: string, full = false) =>
  requestJson<{ full: boolean; providers: ScanReport[] }>(
    "/api/v1/search/reindex",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider_id: providerId ?? null, full }),
    },
  );

// -- transfers ----------------------------------------------------------

export type TransferItem = {
  id: string;
  source_provider_id: string;
  destination_provider_id: string | null;
  source_file_id: string | null;
  destination_file_id: string | null;
  transfer_type: string;
  status: string;
  bytes_transferred: number;
  total_bytes: number | null;
  verification_status: string | null;
  error_message: string | null;
  retry_payload: string | null;
  created_at: string;
  updated_at: string;
};

export type TransfersList = {
  items: TransferItem[];
  total: number;
  limit: number;
  offset: number;
};

export const fetchTransfers = (params: {
  status?: string;
  transferType?: string;
  limit?: number;
  offset?: number;
} = {}) =>
  requestJson<TransfersList>(
    `/api/v1/transfers${query({
      status: params.status,
      transfer_type: params.transferType,
      limit: params.limit,
      offset: params.offset,
    })}`,
  );

export const retryTransfer = (id: string) =>
  requestJson<TransferItem>(
    `/api/v1/transfers/${encodeURIComponent(id)}/retry`,
    { method: "POST" },
  );

export const cancelTransfer = (id: string) =>
  requestJson<TransferItem>(
    `/api/v1/transfers/${encodeURIComponent(id)}/cancel`,
    { method: "POST" },
  );

// -- routing ------------------------------------------------------------

export type RoutingCandidate = {
  provider_id: string;
  eligible: boolean;
  reasons: string[];
  status: string;
  enabled: boolean;
  free_bytes: number | null;
  total_bytes: number | null;
  max_file_size_bytes: number | null;
  priority: number;
  score: number | null;
};

export type RoutingDecision = {
  provider_id: string | null;
  mode: "automatic" | "manual";
  reason: string;
  size_bytes: number | null;
  preview: boolean;
  candidates: RoutingCandidate[];
};

export type RoutingRules = {
  default_provider_id: string | null;
  min_free_bytes: number;
  provider_priorities: Record<string, number>;
};

export const fetchRoutingDecision = (params: {
  sizeBytes?: number;
  providerId?: string;
} = {}) =>
  requestJson<RoutingDecision>(
    `/api/v1/routing/decision${query({
      size_bytes: params.sizeBytes,
      provider_id: params.providerId,
    })}`,
  );

export const fetchRoutingRules = () =>
  requestJson<RoutingRules>("/api/v1/routing/rules");

export const saveRoutingRules = (body: {
  default_provider_id?: string | null;
  default_provider_id_set?: boolean;
  min_free_bytes?: number;
  provider_priorities?: Record<string, number>;
}) =>
  requestJson<RoutingRules>("/api/v1/routing/rules", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

// -- auth (Phase 8) -----------------------------------------------------

export type AuthSession = {
  authenticated: boolean;
  setup_required: boolean;
  expires_at: string | null;
};

export const fetchAuthSession = () =>
  requestJson<AuthSession>("/api/v1/auth/session");

export const setupPassword = (password: string) =>
  requestJson<{ setup: boolean }>("/api/v1/auth/setup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });

export const login = (password: string) =>
  requestJson<{ authenticated: boolean; expires_at: string }>(
    "/api/v1/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    },
  );

export const logout = () =>
  requestJson<{ logged_out: boolean }>("/api/v1/auth/logout", {
    method: "POST",
  });

export const changePassword = (
  currentPassword: string,
  newPassword: string,
) =>
  requestJson<{ changed: boolean; re_login_required: boolean }>(
    "/api/v1/auth/change-password",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    },
  );
