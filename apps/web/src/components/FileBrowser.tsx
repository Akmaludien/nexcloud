import { useCallback, useEffect, useRef, useState } from "react";
import {
  copyFile,
  createFolder,
  deleteFile,
  downloadFile,
  fetchFiles,
  fetchProviders,
  moveFile,
  renameFile,
  uploadFile,
  type FileItem,
  type FilesList,
  type FolderItem,
  type ProviderView,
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
  ErrorBox,
  Loading,
  Section,
  buttonDanger,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "./ui";

const PAGE_SIZE = 50;

type Crumb = { id: string; name: string };
type Action =
  | { kind: "rename"; file: FileItem }
  | { kind: "move"; file: FileItem }
  | { kind: "copy"; file: FileItem }
  | { kind: "delete"; file: FileItem }
  | null;

function providerBadge(providerId: string) {
  if (providerId === "local-hdd") {
    return {
      label: "Laptop HDD",
      cls: "bg-emerald-500/10 text-emerald-400 border-emerald-500/25",
    };
  }
  if (providerId.includes("drive") || providerId.includes("gdrive")) {
    return {
      label: providerId.replace("gdrive_", "GDrive: ").replace("gdrive-", "GDrive: "),
      cls: "bg-sky-500/10 text-sky-400 border-sky-500/25",
    };
  }
  if (providerId.includes("mega")) {
    return {
      label: providerId.startsWith("mega-") ? `MEGA (${providerId.slice(5, 9)})` : "MEGA",
      cls: "bg-rose-500/10 text-rose-400 border-rose-500/25",
    };
  }
  if (providerId.includes("telegram")) {
    return {
      label: providerId.startsWith("telegram-") ? `Telegram (${providerId.slice(9, 13)})` : "Telegram",
      cls: "bg-cyan-500/10 text-cyan-400 border-cyan-500/25",
    };
  }
  if (providerId.includes("webdav")) {
    return {
      label: providerId.startsWith("webdav-") ? `WebDAV (${providerId.slice(7, 11)})` : "WebDAV",
      cls: "bg-amber-500/10 text-amber-400 border-amber-500/25",
    };
  }
  return {
    label: providerId,
    cls: "bg-slate-800 text-slate-300 border-slate-700",
  };
}

export default function FileBrowser() {
  const [providers, setProviders] = useState<ProviderView[]>([]);
  const [providerId, setProviderId] = useState<string>("");
  const [crumbs, setCrumbs] = useState<Crumb[]>([]);
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<FilesList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [action, setAction] = useState<Action>(null);
  const [busy, setBusy] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [showFolder, setShowFolder] = useState(false);
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [selectedFile, setSelectedFile] = useState<FileItem | null>(null);
  const [openActionId, setOpenActionId] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const folderId = crumbs.length > 0 ? crumbs[crumbs.length - 1].id : undefined;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [files, providersRes] = await Promise.all([
        fetchFiles({
          providerId: providerId || undefined,
          folderId,
          limit: PAGE_SIZE,
          offset,
        }),
        fetchProviders(),
      ]);
      setData(files);
      setProviders(providersRes.providers);
      if (files.items.length > 0 && !selectedFile) {
        setSelectedFile(files.items[0]);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [providerId, folderId, offset]);

  useEffect(() => {
    void load();
  }, [load]);

  const reload = useCallback(() => {
    setAction(null);
    void load();
  }, [load]);

  const changeProvider = (id: string) => {
    setProviderId(id);
    setCrumbs([]);
    setOffset(0);
    setAction(null);
  };

  const enterFolder = (folder: FolderItem) => {
    setCrumbs((prev) => [...prev, { id: folder.id, name: folder.name }]);
    setOffset(0);
    setAction(null);
  };

  const goCrumb = (index: number) => {
    setCrumbs((prev) => prev.slice(0, index + 1));
    setOffset(0);
    setAction(null);
  };

  const goRoot = () => {
    setCrumbs([]);
    setOffset(0);
    setAction(null);
  };

  const runMutation = async (fn: () => Promise<unknown>, okText: string) => {
    setBusy(true);
    setNotice(null);
    try {
      await fn();
      setNotice({ ok: true, text: okText });
      reload();
    } catch (err) {
      setNotice({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  const handleDownload = async (file: FileItem) => {
    setBusy(true);
    setNotice(null);
    try {
      await downloadFile(file.id, file.name);
      setNotice({ ok: true, text: `Mengunduh ${file.name}.` });
    } catch (err) {
      setNotice({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  const offlineIds = new Set(
    (data?.providers ?? [])
      .filter((p) => p.status === "offline")
      .map((p) => p.provider_id),
  );
  const anyOffline = offlineIds.size > 0;

  return (
    <div className="space-y-5">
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
            <span>Ada provider offline: metadata di bawah ini adalah cache.</span>
          </p>
          <p className="mt-1 text-amber-200/90 text-sm">
            File dari provider offline tidak bisa diunduh, diubah, atau
            dihapus saat ini. Metadata stale bukan bukti file masih tersedia secara fisik.
          </p>
        </div>
      )}

      <Section
        title="File"
        subtitle="Browse file dan folder dari indeks metadata. Operasi tulis ditolak backend (503) saat provider offline."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {/* View Mode Toggle */}
            <div className="flex items-center rounded-lg border border-white/10 bg-[#141822] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode("grid")}
                className={`px-3 py-1.5 rounded-md transition-colors cursor-pointer flex items-center gap-1.5 ${
                  viewMode === "grid"
                    ? "bg-slate-800 text-white font-medium"
                    : "text-slate-400 hover:text-slate-200"
                }`}
                title="Grid View"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="w-3.5 h-3.5"
                  aria-hidden="true"
                >
                  <rect x="3" y="3" width="7" height="7" />
                  <rect x="14" y="3" width="7" height="7" />
                  <rect x="14" y="14" width="7" height="7" />
                  <rect x="3" y="14" width="7" height="7" />
                </svg>
                <span>Grid</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                className={`px-3 py-1.5 rounded-md transition-colors cursor-pointer flex items-center gap-1.5 ${
                  viewMode === "list"
                    ? "bg-slate-800 text-white font-medium"
                    : "text-slate-400 hover:text-slate-200"
                }`}
                title="List View"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="w-3.5 h-3.5"
                  aria-hidden="true"
                >
                  <line x1="8" y1="6" x2="21" y2="6" />
                  <line x1="8" y1="12" x2="21" y2="12" />
                  <line x1="8" y1="18" x2="21" y2="18" />
                  <line x1="3" y1="6" x2="3.01" y2="6" />
                  <line x1="3" y1="12" x2="3.01" y2="12" />
                  <line x1="3" y1="18" x2="3.01" y2="18" />
                </svg>
                <span>List</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => setShowUpload((v) => !v)}
              className={buttonPrimary}
            >
              Upload file
            </button>
            <button
              type="button"
              onClick={() => setShowFolder((v) => !v)}
              className={buttonSecondary}
            >
              Buat folder
            </button>
            <button type="button" onClick={() => void load()} className={buttonSecondary}>
              Refresh
            </button>
          </div>
        }
      >
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-sm text-slate-400" htmlFor="fb-provider">
            Provider:
          </label>
          <select
            id="fb-provider"
            value={providerId}
            onChange={(e) => changeProvider(e.target.value)}
            className={inputClass}
          >
            <option value="">Semua provider</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.status})
              </option>
            ))}
          </select>

          {/* Breadcrumb Navigation */}
          <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-sm">
            <button
              type="button"
              onClick={goRoot}
              className="px-2.5 py-1.5 rounded-lg text-amber-400 hover:bg-[#18181c] transition-colors cursor-pointer flex items-center gap-1.5 font-medium"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="w-4 h-4 shrink-0"
                aria-hidden="true"
              >
                <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
                <polyline points="9 22 9 12 15 12 15 22" />
              </svg>
              <span>Semua file</span>
            </button>
            {crumbs.map((c, i) => (
              <span key={c.id} className="flex items-center gap-1.5">
                <span className="text-zinc-600">/</span>
                <button
                  type="button"
                  onClick={() => goCrumb(i)}
                  className="px-2 py-1 rounded-md text-amber-400 hover:bg-[#18181c] transition-colors cursor-pointer font-medium"
                >
                  {c.name}
                </button>
              </span>
            ))}
          </nav>
        </div>

        {notice && (
          <div
            className={`mt-4 rounded-xl border p-3.5 text-sm backdrop-blur ${
              notice.ok
                ? "border-emerald-500/25 bg-emerald-950/30 text-emerald-200"
                : "border-rose-500/25 bg-rose-950/30 text-rose-200"
            }`}
          >
            {notice.text}
          </div>
        )}

        {showUpload && (
          <UploadForm
            providers={providers}
            busy={busy}
            fileInputRef={fileInputRef}
            onDone={(ok, text) => {
              setNotice({ ok, text });
              if (ok) {
                setShowUpload(false);
                reload();
              }
            }}
            onCancel={() => setShowUpload(false)}
          />
        )}

        {showFolder && (
          <CreateFolderForm
            providers={providers}
            busy={busy}
            onDone={(ok, text) => {
              setNotice({ ok, text });
              if (ok) {
                setShowFolder(false);
                reload();
              }
            }}
            onCancel={() => setShowFolder(false)}
          />
        )}

        <div className="mt-4">
          {loading && <Loading text="Memuat file…" />}
          {error && !loading && (
            <ErrorBox message={error} onRetry={() => void load()} />
          )}

          {!loading && !error && data && (
            <>
              {data.folders.length === 0 && data.items.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-8 text-center">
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
                  <p className="text-sm font-medium text-slate-300">
                    {data.total === 0
                      ? "Belum ada file terindeks di sini. Upload file atau jalankan reindex dari tab Cari."
                      : "Tidak ada file di halaman ini."}
                  </p>
                  {data.total === 0 && (
                    <div className="mt-4 flex flex-wrap justify-center gap-2">
                      <button
                        type="button"
                        onClick={() => setShowUpload(true)}
                        className={buttonPrimary}
                      >
                        Upload file sekarang
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowFolder(true)}
                        className={buttonSecondary}
                      >
                        Buat folder baru
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <div className="space-y-6">
                  {/* FOLDERS GRID */}
                  {data.folders.length > 0 && (
                    <div>
                      <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Folder ({data.folders.length})
                      </h3>
                      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                        {data.folders.map((folder) => (
                          <button
                            key={folder.id}
                            type="button"
                            onClick={() => enterFolder(folder)}
                            className="p-3 rounded-xl bg-[#141417] border border-[#28282e] hover:border-amber-500/40 hover:bg-[#18181c] transition-all cursor-pointer flex items-center justify-between text-left group w-full"
                          >
                            <div className="flex items-center gap-3 min-w-0">
                              <div className="w-8 h-8 rounded-lg bg-amber-500/10 text-amber-400 flex items-center justify-center shrink-0">
                                <svg
                                  viewBox="0 0 24 24"
                                  fill="none"
                                  stroke="currentColor"
                                  strokeWidth="1.75"
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  className="w-4 h-4 text-amber-400"
                                  aria-hidden="true"
                                >
                                  <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
                                </svg>
                              </div>
                              <div className="min-w-0">
                                <p className="text-xs font-medium text-slate-200 group-hover:text-white truncate">
                                  {folder.name}
                                </p>
                                <p className="text-[10px] text-slate-400 font-mono">
                                  {folder.provider_id}
                                </p>
                              </div>
                            </div>
                            <span className="text-slate-600 group-hover:text-slate-300 text-xs">→</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* FILES SECTION */}
                  {data.items.length > 0 && (
                    <div>
                      <div className="mb-2.5 flex items-center justify-between">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                          File ({data.items.length})
                        </h3>
                        <span className="text-[11px] text-slate-400">
                          Satu file = satu provider
                        </span>
                      </div>

                      {/* GRID VIEW */}
                      {viewMode === "grid" ? (
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3.5">
                          {data.items.map((file) => {
                            const pBadge = providerBadge(file.provider_id);
                            const downloadable =
                              file.availability_status === "available" ||
                              file.availability_status === "unverified";
                            const providerOffline = offlineIds.has(file.provider_id);
                            const isSelected = selectedFile?.id === file.id;

                            return (
                              <div
                                key={file.id}
                                onClick={() => setSelectedFile(file)}
                                className={`p-4 rounded-xl bg-[#141417] border transition-all cursor-pointer group flex flex-col justify-between ${
                                  isSelected
                                    ? "border-amber-500 ring-1 ring-amber-500/40 bg-[#18181c]"
                                    : "border-[#28282e] hover:border-amber-500/30 hover:bg-[#18181c]"
                                }`}
                              >
                                <div>
                                  <div className="flex items-start justify-between gap-2">
                                    <svg
                                      viewBox="0 0 24 24"
                                      fill="none"
                                      stroke="currentColor"
                                      strokeWidth="1.75"
                                      strokeLinecap="round"
                                      strokeLinejoin="round"
                                      className="w-7 h-7 text-amber-400 shrink-0"
                                      aria-hidden="true"
                                    >
                                      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                                      <polyline points="14 2 14 8 20 8" />
                                    </svg>
                                    <span
                                      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-mono border ${pBadge.cls}`}
                                    >
                                      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
                                      <span>{pBadge.label}</span>
                                    </span>
                                  </div>

                                  <div className="mt-3">
                                    <p className="text-sm font-semibold text-zinc-100 group-hover:text-amber-300 transition-colors truncate">
                                      {file.name}
                                    </p>
                                    <div className="mt-1 flex items-center justify-between text-xs text-slate-400 font-mono">
                                      <span>{formatBytes(file.size_bytes)}</span>
                                      <span>{formatDate(file.modified_at)}</span>
                                    </div>
                                  </div>

                                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                                    <Badge
                                      status={file.availability_status}
                                      label={availabilityLabel(file.availability_status)}
                                    />
                                    <Badge
                                      status={file.metadata_freshness}
                                      label={freshnessLabel(file.metadata_freshness)}
                                    />
                                  </div>
                                </div>

                                <div className="mt-3 pt-3 border-t border-slate-800">
                                  <div className="flex items-center gap-2">
                                    <button
                                      type="button"
                                      disabled={!downloadable || providerOffline || busy}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        void handleDownload(file);
                                      }}
                                      title={
                                        providerOffline
                                          ? "Provider offline: file tidak bisa diunduh saat ini"
                                          : !downloadable
                                            ? `File ${availabilityLabel(file.availability_status).toLowerCase()}: tidak bisa diunduh`
                                            : undefined
                                      }
                                      className={buttonSecondary}
                                    >
                                      Download
                                    </button>
                                    <div className="relative inline-block text-left" onClick={(e) => e.stopPropagation()}>
                                      <button
                                        type="button"
                                        disabled={providerOffline || busy}
                                        onClick={() => setOpenActionId(openActionId === file.id ? null : file.id)}
                                        className={buttonSecondary}
                                        aria-haspopup="true"
                                        aria-expanded={openActionId === file.id}
                                      >
                                        Aksi ▾
                                      </button>
                                      {openActionId === file.id && (
                                        <div
                                          className="absolute right-0 z-30 mt-1.5 w-44 rounded-xl border border-slate-800 bg-slate-900 p-1.5 shadow-xl font-sans"
                                        >
                                          <button
                                            type="button"
                                            onClick={() => {
                                              setAction({ kind: "rename", file });
                                              setOpenActionId(null);
                                            }}
                                            className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                          >
                                            Rename
                                          </button>
                                          <button
                                            type="button"
                                            onClick={() => {
                                              setAction({ kind: "move", file });
                                              setOpenActionId(null);
                                            }}
                                            className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                          >
                                            Pindah
                                          </button>
                                          <button
                                            type="button"
                                            onClick={() => {
                                              setAction({ kind: "copy", file });
                                              setOpenActionId(null);
                                            }}
                                            className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                          >
                                            Salin
                                          </button>
                                          <div className="my-1 border-t border-slate-800" />
                                          <button
                                            type="button"
                                            onClick={() => {
                                              setAction({ kind: "delete", file });
                                              setOpenActionId(null);
                                            }}
                                            className="w-full text-left px-3 py-2 rounded-lg text-sm text-rose-400 hover:bg-rose-950/50 hover:text-rose-200 transition-colors cursor-pointer"
                                          >
                                            Hapus
                                          </button>
                                        </div>
                                      )}
                                    </div>
                                  </div>

                                  {action?.file.id === file.id && (
                                    <div className="mt-3 pt-2 border-t border-white/5" onClick={(e) => e.stopPropagation()}>
                                      {action.kind === "rename" && (
                                        <RenameForm
                                          file={file}
                                          busy={busy}
                                          onSubmit={(name) =>
                                            void runMutation(
                                              () => renameFile(file.id, name),
                                              `Nama diubah menjadi ${name}.`,
                                            )
                                          }
                                          onCancel={() => setAction(null)}
                                        />
                                      )}
                                      {action.kind === "move" && (
                                        <MoveCopyForm
                                          file={file}
                                          mode="move"
                                          providers={providers}
                                          busy={busy}
                                          onSubmit={(destProvider, destPath) =>
                                            void runMutation(
                                              () => moveFile(file.id, destProvider, destPath),
                                              `File dipindah ke ${destPath}.`,
                                            )
                                          }
                                          onCancel={() => setAction(null)}
                                        />
                                      )}
                                      {action.kind === "copy" && (
                                        <MoveCopyForm
                                          file={file}
                                          mode="copy"
                                          providers={providers}
                                          busy={busy}
                                          onSubmit={(destProvider, destPath) =>
                                            void runMutation(
                                              () => copyFile(file.id, destProvider, destPath),
                                              `Salinan dibuat di ${destPath}.`,
                                            )
                                          }
                                          onCancel={() => setAction(null)}
                                        />
                                      )}
                                      {action.kind === "delete" && (
                                        <div className="rounded-lg border border-rose-500/20 bg-rose-950/40 p-3 text-xs">
                                          <p className="font-semibold text-rose-300">
                                            Hapus {file.name}?
                                          </p>
                                          <p className="mt-1 text-rose-200/80">
                                            File dihapus dari provider dan tersisa sebagai tombstone.
                                          </p>
                                          <div className="mt-2.5 flex gap-2">
                                            <button
                                              type="button"
                                              disabled={busy}
                                              onClick={() =>
                                                void runMutation(
                                                  () => deleteFile(file.id),
                                                  `${file.name} dihapus.`,
                                                )
                                              }
                                              className={buttonDanger}
                                            >
                                              Ya, hapus
                                            </button>
                                            <button
                                              type="button"
                                              onClick={() => setAction(null)}
                                              className={buttonSecondary}
                                            >
                                              Batal
                                            </button>
                                          </div>
                                        </div>
                                      )}
                                    </div>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      ) : (
                        /* LIST VIEW */
                        <div className="rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
                          <div className="overflow-x-auto">
                            <table className="w-full text-left text-sm">
                              <thead>
                                <tr className="border-b border-slate-800 text-slate-400 bg-slate-900/60 font-mono text-xs">
                                  <th className="py-3 px-4 font-medium">Nama File</th>
                                  <th className="py-3 px-3 font-medium">Provider</th>
                                  <th className="py-3 px-3 font-medium">Ukuran</th>
                                  <th className="py-3 px-3 font-medium">Status</th>
                                  <th className="py-3 px-3 font-medium">Diubah</th>
                                  <th className="py-3 px-4 font-medium text-right">Aksi</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-800 font-mono">
                                {data.items.map((file) => {
                                  const downloadable =
                                    file.availability_status === "available" ||
                                    file.availability_status === "unverified";
                                  const providerOffline = offlineIds.has(file.provider_id);
                                  return (
                                    <tr
                                      key={file.id}
                                      onClick={() => setSelectedFile(file)}
                                      className="hover:bg-slate-900/60 transition-colors cursor-pointer"
                                    >
                                      <td className="py-3 px-4 flex items-center gap-2.5 text-slate-200">
                                        <svg
                                          viewBox="0 0 24 24"
                                          fill="none"
                                          stroke="currentColor"
                                          strokeWidth="1.75"
                                          strokeLinecap="round"
                                          strokeLinejoin="round"
                                          className="w-4 h-4 text-amber-400 shrink-0"
                                          aria-hidden="true"
                                        >
                                          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                                          <polyline points="14 2 14 8 20 8" />
                                        </svg>
                                        <span className="font-sans font-medium text-white truncate max-w-xs text-base">
                                          {file.name}
                                        </span>
                                      </td>
                                      <td className="py-3 px-3 text-zinc-400 font-mono text-xs">
                                        {file.provider_id}
                                      </td>
                                      <td className="py-3 px-3 text-slate-400 text-xs">
                                        {formatBytes(file.size_bytes)}
                                      </td>
                                      <td className="py-3 px-3 text-xs">
                                        <span className="text-emerald-400 font-medium">
                                          {availabilityLabel(file.availability_status)} • {freshnessLabel(file.metadata_freshness)}
                                        </span>
                                      </td>
                                      <td className="py-3 px-3 text-slate-400 text-xs">
                                        {formatDate(file.modified_at)}
                                      </td>
                                      <td className="py-3 px-4 text-right">
                                        <div className="flex items-center justify-end gap-2" onClick={(e) => e.stopPropagation()}>
                                          <button
                                            type="button"
                                            disabled={!downloadable || providerOffline || busy}
                                            onClick={() => void handleDownload(file)}
                                            className={buttonSecondary}
                                          >
                                            Download
                                          </button>
                                          <div className="relative inline-block text-left" onClick={(e) => e.stopPropagation()}>
                                            <button
                                              type="button"
                                              disabled={providerOffline || busy}
                                              onClick={() => setOpenActionId(openActionId === file.id ? null : file.id)}
                                              className={buttonSecondary}
                                              aria-haspopup="true"
                                              aria-expanded={openActionId === file.id}
                                            >
                                              Aksi ▾
                                            </button>
                                            {openActionId === file.id && (
                                              <div
                                                
                                                className="absolute right-0 z-30 mt-1.5 w-44 rounded-xl border border-slate-800 bg-slate-900 p-1.5 shadow-xl font-sans text-left"
                                              >
                                                <button
                                                  type="button"
                                                  
                                                  onClick={() => {
                                                    setAction({ kind: "rename", file });
                                                    setOpenActionId(null);
                                                  }}
                                                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                                >
                                                  Rename
                                                </button>
                                                <button
                                                  type="button"
                                                  
                                                  onClick={() => {
                                                    setAction({ kind: "move", file });
                                                    setOpenActionId(null);
                                                  }}
                                                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                                >
                                                  Pindah
                                                </button>
                                                <button
                                                  type="button"
                                                  
                                                  onClick={() => {
                                                    setAction({ kind: "copy", file });
                                                    setOpenActionId(null);
                                                  }}
                                                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
                                                >
                                                  Salin
                                                </button>
                                                <div className="my-1 border-t border-slate-800" />
                                                <button
                                                  type="button"
                                                  
                                                  onClick={() => {
                                                    setAction({ kind: "delete", file });
                                                    setOpenActionId(null);
                                                  }}
                                                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-rose-400 hover:bg-rose-950/50 hover:text-rose-200 transition-colors cursor-pointer"
                                                >
                                                  Hapus
                                                </button>
                                              </div>
                                            )}
                                          </div>
                                        </div>
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {data.total > PAGE_SIZE && (
                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <span className="text-slate-400 font-mono text-xs">
                    Menampilkan {offset + 1} - {Math.min(offset + PAGE_SIZE, data.total)} dari {data.total} file
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={offset === 0}
                      onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                      className={buttonSecondary}
                    >
                      ← Sebelumnya
                    </button>
                    <button
                      type="button"
                      disabled={offset + PAGE_SIZE >= data.total}
                      onClick={() => setOffset((o) => o + PAGE_SIZE)}
                      className={buttonSecondary}
                    >
                      Berikutnya →
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </Section>
    </div>
  );
}

function UploadForm({
  providers,
  busy,
  fileInputRef,
  onDone,
  onCancel,
}: {
  providers: ProviderView[];
  busy: boolean;
  fileInputRef: React.RefObject<HTMLInputElement | null>;
  onDone: (ok: boolean, text: string) => void;
  onCancel: () => void;
}) {
  const [path, setPath] = useState("");
  const [providerId, setProviderId] = useState("");
  const [uploading, setUploading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const input = fileInputRef.current;
    if (!input?.files?.[0]) {
      onDone(false, "Pilih file dulu.");
      return;
    }
    const file = input.files[0];
    const destPath = path.trim() || file.name;
    setUploading(true);
    try {
      const row = await uploadFile({
        file,
        path: destPath,
        providerId: providerId || undefined,
      });
      onDone(true, `Upload berhasil: ${row.path} (${row.provider_id}).`);
    } catch (err) {
      onDone(false, errorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  return (
    <form
      onSubmit={submit}
      className="mt-4 space-y-3 rounded-xl border border-white/10 bg-[#121620] p-4 backdrop-blur shadow-sm"
    >
      <h3 className="font-semibold text-white text-sm">Upload file</h3>
      <div>
        <label className="mb-1 block text-xs text-slate-400 font-medium" htmlFor="upload-file">
          File
        </label>
        <input
          id="upload-file"
          ref={fileInputRef}
          type="file"
          required
          className="w-full text-xs text-zinc-300 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-medium file:bg-amber-500/20 file:text-amber-300 hover:file:bg-amber-500/30 cursor-pointer"
        />
      </div>
      <div>
        <label className="mb-1 block text-xs text-slate-400 font-medium" htmlFor="upload-path">
          Path tujuan (relatif, termasuk nama file; kosong = nama file asli)
        </label>
        <input
          id="upload-path"
          value={path}
          onChange={(e) => setPath(e.target.value)}
          placeholder="contoh: docs/laporan.txt"
          className={`${inputClass} w-full`}
        />
      </div>
      <div>
        <label className="mb-1 block text-xs text-slate-400 font-medium" htmlFor="upload-provider">
          Provider (kosong = routing otomatis)
        </label>
        <select
          id="upload-provider"
          value={providerId}
          onChange={(e) => setProviderId(e.target.value)}
          className={`${inputClass} w-full`}
        >
          <option value="">Otomatis (routing)</option>
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.status})
            </option>
          ))}
        </select>
      </div>
      <div className="flex gap-2 pt-1">
        <button type="submit" disabled={busy || uploading} className={buttonPrimary}>
          {uploading ? "Mengupload…" : "Upload"}
        </button>
        <button type="button" onClick={onCancel} className={buttonSecondary}>
          Batal
        </button>
      </div>
    </form>
  );
}

function CreateFolderForm({
  providers,
  busy,
  onDone,
  onCancel,
}: {
  providers: ProviderView[];
  busy: boolean;
  onDone: (ok: boolean, text: string) => void;
  onCancel: () => void;
}) {
  const [providerId, setProviderId] = useState(providers[0]?.id ?? "");
  const [path, setPath] = useState("");
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!providerId) {
      onDone(false, "Pilih provider dulu.");
      return;
    }
    if (!path.trim()) {
      onDone(false, "Isi path folder dulu.");
      return;
    }
    setSaving(true);
    try {
      const folder = await createFolder(providerId, path.trim());
      onDone(true, `Folder dibuat: ${folder.path}.`);
    } catch (err) {
      onDone(false, errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={submit}
      className="mt-4 space-y-3 rounded-xl border border-white/10 bg-[#121620] p-4 backdrop-blur shadow-sm"
    >
      <h3 className="font-semibold text-white text-sm">Buat folder</h3>
      <div>
        <label className="mb-1 block text-xs text-slate-400 font-medium" htmlFor="folder-provider">
          Provider
        </label>
        <select
          id="folder-provider"
          value={providerId}
          onChange={(e) => setProviderId(e.target.value)}
          className={`${inputClass} w-full`}
        >
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.status})
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="mb-1 block text-xs text-slate-400 font-medium" htmlFor="folder-path">
          Path folder
        </label>
        <input
          id="folder-path"
          value={path}
          onChange={(e) => setPath(e.target.value)}
          placeholder="contoh: docs/2026"
          className={`${inputClass} w-full`}
        />
      </div>
      <div className="flex gap-2 pt-1">
        <button type="submit" disabled={busy || saving} className={buttonPrimary}>
          {saving ? "Menyimpan…" : "Buat folder"}
        </button>
        <button type="button" onClick={onCancel} className={buttonSecondary}>
          Batal
        </button>
      </div>
    </form>
  );
}

function RenameForm({
  file,
  busy,
  onSubmit,
  onCancel,
}: {
  file: FileItem;
  busy: boolean;
  onSubmit: (name: string) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState(file.name);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (name.trim() && name.trim() !== file.name) onSubmit(name.trim());
      }}
      className="flex flex-wrap gap-2"
    >
      <input
        aria-label="Nama baru"
        value={name}
        onChange={(e) => setName(e.target.value)}
        className={`${inputClass} min-w-48 flex-1`}
      />
      <button type="submit" disabled={busy} className={buttonPrimary}>
        Simpan
      </button>
      <button type="button" onClick={onCancel} className={buttonSecondary}>
        Batal
      </button>
    </form>
  );
}

function MoveCopyForm({
  file,
  mode,
  providers,
  busy,
  onSubmit,
  onCancel,
}: {
  file: FileItem;
  mode: "move" | "copy";
  providers: ProviderView[];
  busy: boolean;
  onSubmit: (destProvider: string, destPath: string) => void;
  onCancel: () => void;
}) {
  const [destProvider, setDestProvider] = useState(file.provider_id);
  const [destPath, setDestPath] = useState(file.path);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (destPath.trim()) onSubmit(destProvider, destPath.trim());
      }}
      className="space-y-2 rounded-xl border border-white/10 bg-[#141822] p-3"
    >
      <p className="text-xs text-slate-400">
        {mode === "move"
          ? "Pindah file (UUID tetap, tujuan diverifikasi dulu)."
          : "Salin file (salinan mendapat UUID baru). Pindah/salin antarprovider belum didukung sampai Phase 2."}
      </p>
      <div className="flex flex-wrap gap-2">
        <select
          aria-label="Provider tujuan"
          value={destProvider}
          onChange={(e) => setDestProvider(e.target.value)}
          className={inputClass}
        >
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <input
          aria-label="Path tujuan"
          value={destPath}
          onChange={(e) => setDestPath(e.target.value)}
          className={`${inputClass} min-w-48 flex-1`}
        />
        <button type="submit" disabled={busy} className={buttonPrimary}>
          {mode === "move" ? "Pindah" : "Salin"}
        </button>
        <button type="button" onClick={onCancel} className={buttonSecondary}>
          Batal
        </button>
      </div>
    </form>
  );
}
