import { vi } from "vitest";

/** Stub global fetch untuk test : fetch di-MOCK DI TEST SAJA, bukan di
 * UI produksi. Handler menerima URL + init dan mengembalikan
 * {status?, body}. Semua panggilan tercatat di `calls` untuk assert
 * (mis. memastikan DELETE delete memakai ?confirm=true). */

export type FetchResult = { status?: number; body: unknown };
export type FetchHandler = (
  url: string,
  init?: RequestInit,
) => FetchResult | Promise<FetchResult>;

export function stubFetch(handler: FetchHandler) {
  const calls: { url: string; init?: RequestInit }[] = [];
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    const res = await handler(url, init);
    const status = res.status ?? 200;
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => res.body,
      blob: async () => new Blob(["isi-file"]),
      text: async () => JSON.stringify(res.body),
    };
  });
  vi.stubGlobal("fetch", fn);
  return { calls, fn };
}

export const HEALTH = {
  status: "ok",
  service: "nexcloud-api",
  version: "0.8.0",
  phase: 8,
  database: { connected: true, schema_version: 3 },
  providers: [{ provider_id: "local-hdd", status: "online", last_checked_at: "2026-11-06T00:00:00Z" }],
  timestamp: "2026-11-06T00:00:00Z",
};

export const CAPABILITIES = {
  phase: 8,
  providers: [
    {
      id: "local-hdd",
      type: "local",
      name: "My Laptop HDD",
      status: "online",
      message: "local storage root is available",
      capabilities: { supports_upload: true },
    },
  ],
  features: {
    health: true,
    version: true,
    storage_abstraction: true,
    metadata_indexing: true,
    search: true,
    file_management: true,
    transfers: true,
    routing: true,
    offline_system: true,
    transfer_recovery: true,
    auth: true,
  },
  not_implemented: [],
};

export const PROVIDER_VIEW = {
  id: "local-hdd",
  name: "My Laptop HDD",
  type: "local",
  remote_name: null,
  status: "online",
  message: "local storage root is available",
  enabled: true,
  last_health_check: "2026-11-06T10:00:00Z",
  last_seen_online: "2026-11-06T10:00:00Z",
  last_successful_scan: "2026-11-06T09:00:00Z",
  total_bytes: 1000000,
  used_bytes: 400000,
  free_bytes: 600000,
  quota_status: null,
  priority: 0,
  last_checked_at: "2026-11-06T10:00:00Z",
  capabilities: { supports_upload: true, supports_download: true },
};

export const METADATA_STATUS = {
  files_total: 3,
  files_fresh: 2,
  files_stale: 1,
  files_unknown_freshness: 0,
  files_available: 2,
  files_offline: 1,
  files_missing: 0,
  files_unverified: 0,
  providers: [
    {
      provider_id: "local-hdd",
      status: "online",
      last_health_check: "2026-11-06T10:00:00Z",
      last_seen_online: "2026-11-06T10:00:00Z",
      last_successful_scan: "2026-11-06T09:00:00Z",
      files_total: 3,
      files_fresh: 2,
      files_stale: 1,
      files_available: 2,
      files_offline: 1,
      files_missing: 0,
      files_unknown_freshness: 0,
      files_unverified: 0,
      folders_total: 1,
    },
  ],
};

export const FILE_A = {
  id: "file-a",
  provider_id: "local-hdd",
  provider_object_id: "docs/laporan.txt",
  parent_id: "folder-docs",
  name: "laporan.txt",
  path: "docs/laporan.txt",
  mime_type: "text/plain",
  size_bytes: 33,
  checksum: "abc123",
  modified_at: "2026-11-06T09:00:00Z",
  indexed_at: "2026-11-06T09:00:00Z",
  metadata_freshness: "fresh",
  availability_status: "available",
  is_starred: false,
  deleted_at: null,
};

export const FILE_OFFLINE = {
  ...FILE_A,
  id: "file-off",
  provider_object_id: "arsip/lama.txt",
  parent_id: null,
  name: "lama.txt",
  path: "arsip/lama.txt",
  metadata_freshness: "stale",
  availability_status: "offline",
};

export const FOLDER_DOCS = {
  id: "folder-docs",
  provider_id: "local-hdd",
  provider_folder_id: null,
  name: "docs",
  parent_id: null,
  path: "docs",
};
