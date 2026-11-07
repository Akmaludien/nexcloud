import { useCallback, useEffect, useState } from "react";
import {
  fetchCapabilities,
  fetchHealth,
  fetchMetadataStatus,
  fetchProviders,
  type Capabilities,
  type Health,
  type MetadataStatus,
  type ProviderView,
} from "../lib/api";
import {
  availabilityLabel,
  errorMessage,
  formatBytes,
  formatDate,
  freshnessLabel,
  providerStatusLabel,
} from "../lib/format";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Loading,
  Section,
  buttonPrimary,
  buttonSecondary,
} from "./ui";

type State =
  | { kind: "loading" }
  | {
      kind: "ready";
      health: Health;
      capabilities: Capabilities;
      metadata: MetadataStatus;
      providers: ProviderView[];
    }
  | { kind: "error"; message: string };

export default function Dashboard({
  onNavigate,
}: {
  onNavigate?: (tab: string) => void;
}) {
  const [state, setState] = useState<State>({ kind: "loading" });

  const load = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      const [health, capabilities, metadata, providersRes] = await Promise.all([
        fetchHealth(),
        fetchCapabilities(),
        fetchMetadataStatus(),
        fetchProviders(),
      ]);
      setState({
        kind: "ready",
        health,
        capabilities,
        metadata,
        providers: providersRes.providers,
      });
    } catch (err) {
      setState({ kind: "error", message: errorMessage(err) });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (state.kind === "loading") return <Loading text="Memuat dashboard…" />;
  if (state.kind === "error")
    return <ErrorBox message={state.message} onRetry={() => void load()} />;

  const { health, capabilities, metadata, providers } = state;
  const offlineProviders = providers.filter((p) => p.status === "offline");
  const anyOffline = offlineProviders.length > 0;

  // Hitung total agregat kapasitas storage yang diketahui
  const totalPoolBytes = providers.reduce<number | null>((acc, p) => {
    if (p.total_bytes === null) return acc;
    return (acc ?? 0) + p.total_bytes;
  }, null);

  const usedPoolBytes = providers.reduce<number | null>((acc, p) => {
    if (p.used_bytes === null) return acc;
    return (acc ?? 0) + p.used_bytes;
  }, null);

  const poolUsedRatio =
    totalPoolBytes && usedPoolBytes ? usedPoolBytes / totalPoolBytes : 0;

  return (
    <div className="space-y-6">
      {anyOffline && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-950/30 p-4 text-base backdrop-blur">
          <p className="font-semibold text-amber-300 flex items-center gap-2">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="w-5 h-5 shrink-0 text-amber-400"
              aria-hidden="true"
            >
              <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
              <line x1="12" y1="9" x2="12" y2="13" />
              <line x1="12" y1="17" x2="12.01" y2="17" />
            </svg>
            <span>{offlineProviders.map((p) => p.name).join(", ")} sedang offline</span>
          </p>
          <p className="mt-1 text-amber-200/90 text-sm">
            Metadata dari provider offline hanyalah cache: file tidak
            bisa diunduh atau ditulis saat ini. Metadata stale bukan bukti
            file masih tersedia secara fisik.
          </p>
        </div>
      )}

      {/* SECTION UTAMA (HERO VARIANT): RINGKASAN KAPASITAS & BACKEND */}
      <Section
        variant="hero"
        title="Status sistem dan penyimpanan"
        subtitle="Data live dari /api/v1/system/health dan /system/capabilities."
        actions={
          <button type="button" onClick={() => void load()} className={buttonPrimary}>
            Refresh
          </button>
        }
      >
        <div className="space-y-6">
          {/* Baris Metrik Utama */}
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm font-medium text-slate-400 block">Status backend</span>
              <div className="mt-2 flex items-center gap-1.5">
                <Badge
                  status={health.status === "ok" ? "online" : "degraded"}
                  label={health.status === "ok" ? "Online" : "Degraded"}
                />
              </div>
            </div>
            <div className="p-4 rounded-xl bg-[#111113] border border-[#28282e]">
              <span className="text-sm font-medium text-zinc-400 block">Versi backend</span>
              <span className="mt-1.5 font-mono text-base font-semibold text-zinc-200 block">{health.version}</span>
            </div>
            <div className="p-4 rounded-xl bg-[#111113] border border-[#28282e]">
              <span className="text-sm font-medium text-zinc-400 block">Fase rilis</span>
              <span className="mt-1.5 font-mono text-base font-semibold text-zinc-200 block">{health.phase}</span>
            </div>
            <div className="p-4 rounded-xl bg-[#111113] border border-[#28282e]">
              <span className="text-sm font-medium text-zinc-400 block">Database</span>
              <span className="mt-1.5 font-mono text-sm text-zinc-200 block truncate">
                {health.database.connected
                  ? `schema v${health.database.schema_version}`
                  : "tidak terhubung"}
              </span>
            </div>
            <div className="p-4 rounded-xl bg-[#111113] border border-[#28282e]">
              <span className="text-sm font-medium text-zinc-400 block">Provider terhubung</span>
              <span className="mt-1.5 font-mono text-2xl font-bold text-amber-400 block">{providers.length}</span>
            </div>
            <div className="p-4 rounded-xl bg-[#111113] border border-[#28282e]">
              <span className="text-sm font-medium text-zinc-400 block">Fitur belum ada</span>
              <span className="mt-1.5 font-mono text-sm text-zinc-400 block truncate">
                {capabilities.not_implemented.length > 0
                  ? capabilities.not_implemented.join(", ")
                  : "Tidak ada"}
              </span>
            </div>
          </div>

          {/* Bar Kapasitas Pool Agregat (Jika Tersedia) */}
          {totalPoolBytes !== null && usedPoolBytes !== null && totalPoolBytes > 0 && (
            <div className="rounded-xl border border-[#28282e] bg-[#111113] p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2 font-mono text-sm">
                <span className="text-zinc-300 font-medium">Penggunaan kapasitas total pool</span>
                <span className="text-zinc-400">
                  {formatBytes(usedPoolBytes)} dari {formatBytes(totalPoolBytes)} ({(poolUsedRatio * 100).toFixed(1)}%)
                </span>
              </div>
              <div className="h-3 w-full overflow-hidden rounded-full bg-[#28282e]">
                <div
                  className={`h-full rounded-full transition-all ${
                    poolUsedRatio > 0.9
                      ? "bg-rose-500"
                      : poolUsedRatio > 0.75
                        ? "bg-amber-400"
                        : "bg-emerald-400"
                  }`}
                  style={{
                    width: `${Math.min(100, Math.max(1, poolUsedRatio * 100))}%`,
                  }}
                />
              </div>
            </div>
          )}
        </div>
      </Section>

      {/* METADATA SUMMARY */}
      <Section
        title="Ringkasan metadata"
        subtitle="Agregat dari /api/v1/system/metadata-status. Hitungan saja: kapasitas yang tidak diketahui tidak pernah disajikan sebagai ruang kosong."
      >
        {metadata.files_total === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-7 text-center">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.75"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="w-10 h-10 mx-auto mb-3 text-slate-500"
              aria-hidden="true"
            >
              <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
            </svg>
            <p className="text-lg font-semibold text-slate-200">
              Belum ada file terindeks
            </p>
            <p className="mt-1 text-sm text-slate-400 max-w-md mx-auto">
              Sistem penyimpanan siap digunakan. Anda dapat mengunggah berkas pertama ke drive lokal atau menjalankan pemindaian ulang jika sudah ada berkas di folder target.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <button
                type="button"
                onClick={() => onNavigate?.("files")}
                className={buttonPrimary}
              >
                Upload file pertama
              </button>
              <button
                type="button"
                onClick={() => onNavigate?.("search")}
                className={buttonSecondary}
              >
                Jalankan reindex
              </button>
            </div>
            {/* Tampilkan hitungan 0 secara jujur */}
            <div className="mt-6 pt-5 border-t border-slate-800/80 flex justify-center gap-6 font-mono text-sm text-slate-400">
              <span>Total file: <strong className="text-slate-200">0</strong></span>
              <span>Segar: <strong className="text-slate-200">0</strong></span>
              <span>Stale: <strong className="text-slate-200">0</strong></span>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm text-slate-400 block font-medium">Total file terindeks</span>
              <span className="mt-1.5 font-mono text-2xl font-bold text-white block">{metadata.files_total}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-emerald-500/20">
              <span className="text-sm text-slate-400 block font-medium">{freshnessLabel("fresh")}</span>
              <span className="mt-1.5 font-mono text-2xl font-bold text-emerald-400 block">{metadata.files_fresh}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-amber-500/20">
              <span className="text-sm text-slate-400 block font-medium">{freshnessLabel("stale")}</span>
              <span className="mt-1.5 font-mono text-2xl font-bold text-amber-400 block">{metadata.files_stale}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-rose-500/20">
              <span className="text-sm text-slate-400 block font-medium">{availabilityLabel("missing")}</span>
              <span className="mt-1.5 font-mono text-2xl font-bold text-rose-400 block">{metadata.files_missing}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm text-slate-400 block font-medium">{availabilityLabel("available")}</span>
              <span className="mt-1.5 font-mono text-xl font-semibold text-slate-200 block">{metadata.files_available}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm text-slate-400 block font-medium">{availabilityLabel("offline")}</span>
              <span className="mt-1.5 font-mono text-xl font-semibold text-slate-200 block">{metadata.files_offline}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm text-slate-400 block font-medium">{availabilityLabel("unverified")}</span>
              <span className="mt-1.5 font-mono text-xl font-semibold text-slate-200 block">{metadata.files_unverified}</span>
            </div>
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-sm text-slate-400 block font-medium">Freshness belum diketahui</span>
              <span className="mt-1.5 font-mono text-xl font-semibold text-slate-200 block">{metadata.files_unknown_freshness}</span>
            </div>
          </div>
        )}
      </Section>

      {/* CONNECTED STORAGE PROVIDERS / DRIVES */}
      <Section
        title="Provider"
        subtitle="Satu file = satu provider, tanpa replikasi otomatis. Provider cloud (Google Drive / MEGA) belum ada: itu Phase 2."
      >
        {providers.length === 0 ? (
          <EmptyState text="Belum ada provider terdaftar." />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {providers.map((p) => {
              const usedRatio =
                p.total_bytes && p.used_bytes ? p.used_bytes / p.total_bytes : 0;
              return (
                <div
                  key={p.id}
                  className="rounded-xl border border-[#28282e] bg-[#111113] p-5 hover:border-amber-500/30 transition-all flex flex-col justify-between"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-[#18181c] border border-[#28282e] flex items-center justify-center text-amber-400 shrink-0">
                          {p.id === "local-hdd" ? (
                            <svg
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="2"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              className="w-5 h-5"
                              aria-hidden="true"
                            >
                              <rect x="2" y="2" width="20" height="8" rx="2" ry="2" />
                              <rect x="2" y="14" width="20" height="8" rx="2" ry="2" />
                              <line x1="6" y1="6" x2="6.01" y2="6" />
                              <line x1="6" y1="18" x2="6.01" y2="18" />
                            </svg>
                          ) : (
                            <svg
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="2"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              className="w-5 h-5"
                              aria-hidden="true"
                            >
                              <path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z" />
                            </svg>
                          )}
                        </div>
                        <div>
                          <p className="font-semibold text-white text-base">{p.name}</p>
                          <span className="font-mono text-xs text-slate-400">
                            {p.id} · {p.type}
                          </span>
                        </div>
                      </div>
                      <Badge status={p.status} label={providerStatusLabel(p.status)} />
                    </div>

                    <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm font-mono">
                      <div>
                        <dt className="text-slate-400">Total kapasitas</dt>
                        <dd className="mt-0.5 text-slate-200 font-semibold">{formatBytes(p.total_bytes)}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Terpakai</dt>
                        <dd className="mt-0.5 text-slate-200 font-semibold">{formatBytes(p.used_bytes)}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Sisa</dt>
                        <dd className="mt-0.5 text-slate-200 font-semibold">{formatBytes(p.free_bytes)}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Terakhir online</dt>
                        <dd className="mt-0.5 text-slate-400 text-xs">
                          {formatDate(p.last_seen_online)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Health check</dt>
                        <dd className="mt-0.5 text-slate-400 text-xs">
                          {formatDate(p.last_health_check)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Scan terakhir</dt>
                        <dd className="mt-0.5 text-slate-400 text-xs">
                          {formatDate(p.last_successful_scan)}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  <div>
                    {p.total_bytes !== null && p.used_bytes !== null && p.total_bytes > 0 ? (
                      <div className="mt-4 pt-3 border-t border-slate-800">
                        <div className="mb-1.5 flex justify-between text-xs font-mono text-slate-400">
                          <span>Penggunaan: {formatBytes(p.used_bytes)} dari {formatBytes(p.total_bytes)}</span>
                          <span>{(usedRatio * 100).toFixed(1)}%</span>
                        </div>
                        <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                          <div
                            className={`h-full rounded-full transition-all ${
                              usedRatio > 0.9
                                ? "bg-rose-500"
                                : usedRatio > 0.75
                                  ? "bg-amber-400"
                                  : "bg-emerald-400"
                            }`}
                            style={{
                              width: `${Math.min(100, Math.max(1, usedRatio * 100))}%`,
                            }}
                          />
                        </div>
                      </div>
                    ) : (
                      <div className="mt-4 pt-3 border-t border-slate-800 text-xs text-slate-400 font-mono">
                        Kapasitas: tidak diketahui (bukan tak terbatas)
                      </div>
                    )}

                    {p.status === "offline" && (
                      <p className="mt-3 text-xs text-amber-300">
                        Provider offline: file di bawahnya hanya metadata cache
                        dan tidak bisa diunduh saat ini.
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Section>
    </div>
  );
}
