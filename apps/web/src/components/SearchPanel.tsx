import { useCallback, useEffect, useState } from "react";
import {
  fetchProviders,
  reindex,
  searchFiles,
  type ScanReport,
  type ProviderView,
  type FileItem,
} from "../lib/api";
import {
  availabilityLabel,
  errorMessage,
  formatBytes,
  formatDate,
  freshnessLabel,
} from "../lib/format";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Loading,
  Section,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "./ui";

export default function SearchPanel() {
  const [q, setQ] = useState("");
  const [providerId, setProviderId] = useState("");
  const [providers, setProviders] = useState<ProviderView[]>([]);
  const [providersError, setProvidersError] = useState<string | null>(null);
  const [results, setResults] = useState<FileItem[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  // Reindex form state
  const [reindexProvider, setReindexProvider] = useState("");
  const [fullScan, setFullScan] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [reindexError, setReindexError] = useState<string | null>(null);
  const [reports, setReports] = useState<ScanReport[] | null>(null);

  const loadProviders = useCallback(async () => {
    try {
      const res = await fetchProviders();
      setProviders(res.providers);
    } catch (err) {
      setProvidersError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void loadProviders();
  }, [loadProviders]);

  const doSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!q.trim()) {
      setSearchError("Masukkan kata kunci dulu.");
      setResults(null);
      return;
    }
    setSearching(true);
    setSearchError(null);
    try {
      const res = await searchFiles(q.trim(), providerId || undefined);
      setResults(res.results);
    } catch (err) {
      setSearchError(errorMessage(err));
    } finally {
      setSearching(false);
    }
  };

  const doReindex = async () => {
    setReindexing(true);
    setReindexError(null);
    setReports(null);
    try {
      const res = await reindex(reindexProvider || undefined, fullScan);
      setReports(res.providers);
    } catch (err) {
      setReindexError(errorMessage(err));
    } finally {
      setReindexing(false);
    }
  };

  return (
    <div className="space-y-6">
      <Section
        title="Cari file"
        subtitle="Pencarian nama file di seluruh indeks metadata. Hasil selalu membawa provider sumbernya: identitas lokasi tidak pernah hilang."
      >
        <form onSubmit={(e) => void doSearch(e)} className="flex flex-wrap gap-3">
          <input
            aria-label="Kata kunci pencarian"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="contoh: laporan, radar, skripsi"
            className={`${inputClass} min-w-48 flex-1`}
          />
          <select
            aria-label="Provider pencarian"
            value={providerId}
            onChange={(e) => setProviderId(e.target.value)}
            className={inputClass}
          >
            <option value="">Semua provider</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <button type="submit" disabled={searching} className={buttonPrimary}>
            {searching ? "Mencari…" : "Cari"}
          </button>
        </form>
        {providersError && (
          <p className="mt-2 text-sm text-amber-300">
            Gagal memuat filter provider: {providersError}
          </p>
        )}

        <div className="mt-5">
          {searching && <Loading text="Mencari file…" />}
          {searchError && <ErrorBox message={searchError} />}
          {!searching && !searchError && results !== null && (
            <div>
              <p className="mb-3 text-sm text-slate-400">
                {results.length} hasil untuk &ldquo;{q}&rdquo;
              </p>
              {results.length === 0 ? (
                <EmptyState text="Tidak ada file yang cocok dengan pencarian Anda." />
              ) : (
                <ul className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-950">
                  {results.map((file) => (
                    <li
                      key={file.id}
                      className="p-4 sm:p-5 hover:bg-slate-900/60 transition-colors"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-3">
                          <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.75"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            className="w-5 h-5 text-amber-400 shrink-0"
                            aria-hidden="true"
                          >
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                            <polyline points="14 2 14 8 20 8" />
                          </svg>
                          <span className="font-semibold text-white text-base">
                            {file.name}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge
                            status={file.metadata_freshness}
                            label={freshnessLabel(file.metadata_freshness)}
                          />
                          <Badge
                            status={file.availability_status}
                            label={availabilityLabel(file.availability_status)}
                          />
                        </div>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 font-mono text-sm text-zinc-400">
                        <span>{file.path}</span>
                        <span>{formatBytes(file.size_bytes)}</span>
                        <span>{file.provider_id}</span>
                        <span>{formatDate(file.modified_at)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </Section>

      <Section
        title="Reindex metadata"
        subtitle="Pindai ulang provider dan perbarui indeks metadata. Scan berjalan sinkron di dalam request: untuk provider lokal ini cepat."
        actions={
          <button
            type="button"
            onClick={() => void doReindex()}
            disabled={reindexing}
            className={buttonSecondary}
          >
            {reindexing ? "Memindai…" : "Jalankan reindex"}
          </button>
        }
      >
        <div className="flex flex-wrap items-center gap-4">
          <select
            aria-label="Provider reindex"
            value={reindexProvider}
            onChange={(e) => setReindexProvider(e.target.value)}
            className={inputClass}
          >
            <option value="">Semua provider</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-base text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={fullScan}
              onChange={(e) => setFullScan(e.target.checked)}
              className="w-4 h-4 rounded border-[#28282e] bg-[#111113] text-amber-600 focus:ring-amber-500"
            />
            <span>Full scan (hitung ulang hash SHA-256 semua berkas)</span>
          </label>
        </div>
        {reindexError && (
          <div className="mt-4">
            <ErrorBox message={reindexError} />
          </div>
        )}
        {reindexing && <Loading text="Memindai provider…" />}
        {!reindexing && reports && (
          <ul className="mt-4 space-y-3">
            {reports.map((r) => (
              <li
                key={r.provider_id}
                className="rounded-xl border border-slate-800 bg-slate-950 p-5 text-base"
              >
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-semibold text-white">{r.provider_id}</span>
                  <Badge
                    status={r.status === "completed" ? "online" : "unknown"}
                    label={r.status === "completed" ? "Selesai" : r.status}
                  />
                  {r.skipped_offline && (
                    <Badge status="offline" label="Dilewati: provider offline" />
                  )}
                </div>
                <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1.5 font-mono text-sm text-slate-300 sm:grid-cols-5">
                  <div>Dilihat: {r.files_seen}</div>
                  <div>Baru: {r.files_new}</div>
                  <div>Diperbarui: {r.files_updated}</div>
                  <div>Hilang: {r.files_missing}</div>
                  <div>Folder: {r.folders_seen}</div>
                </dl>
                {r.errors.length > 0 && (
                  <ul className="mt-3 list-disc pl-5 text-sm text-rose-300 font-mono">
                    {r.errors.map((e: string, i: number) => (
                      <li key={i}>{e}</li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
