import { useCallback, useEffect, useState } from "react";
import {
  connectProvider,
  disconnectProvider,
  fetchProvider,
  fetchProviderAvailability,
  fetchProviders,
  postProviderHealthCheck,
  postProviderReconcile,
  type ConnectProviderPayload,
  type ProviderAvailabilitySummary,
  type ProviderView,
} from "../lib/api";
import {
  errorMessage,
  formatBytes,
  formatDate,
  providerStatusLabel,
} from "../lib/format";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Loading,
  Section,
  buttonDanger,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "./ui";

function formatHumanResult(label: string, res: Record<string, unknown>): string {
  const parts: string[] = [`${label} berhasil.`];
  if (res.status && typeof res.status === "string") {
    parts.push(`Status provider saat ini: ${providerStatusLabel(res.status)}.`);
  }
  if (res.reconnected) {
    parts.push("Koneksi ke provider berhasil dipulihkan.");
  }
  if (res.scan_report && typeof res.scan_report === "object") {
    const sr = res.scan_report as Record<string, number>;
    parts.push(
      `Hasil rekonsiliasi: ${sr.files_new ?? 0} berkas baru terindeks, ${sr.files_updated ?? 0} diperbarui, ${sr.files_missing ?? 0} hilang.`
    );
  }
  return parts.join(" ");
}

export default function ProvidersPanel() {
  const [providers, setProviders] = useState<ProviderView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<{
    view: ProviderView;
    availability: ProviderAvailabilitySummary & { as_of?: string | null };
  } | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [actionResult, setActionResult] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  // Modal Tambah Akun Cloud
  const [showAddModal, setShowAddModal] = useState(false);
  const [addType, setAddType] = useState<"mega" | "telegram" | "gdrive" | "webdav">("mega");
  const [addName, setAddName] = useState("");
  const [addEmail, setAddEmail] = useState("");
  const [addPassword, setAddPassword] = useState("");
  const [addBotToken, setAddBotToken] = useState("");
  const [addChatId, setAddChatId] = useState("");
  const [addClientId, setAddClientId] = useState("");
  const [addClientSecret, setAddClientSecret] = useState("");
  const [addRefreshToken, setAddRefreshToken] = useState("");
  const [addWebdavUrl, setAddWebdavUrl] = useState("");
  const [addWebdavUser, setAddWebdavUser] = useState("");
  const [addWebdavPassword, setAddWebdavPassword] = useState("");
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchProviders();
      setProviders(res.providers);
      if (res.providers.length > 0 && !selectedId) {
        setSelectedId(res.providers[0].id);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void load();
  }, [load]);

  const loadDetail = useCallback(async (id: string) => {
    setSelectedId(id);
    setDetailLoading(true);
    setDetailError(null);
    setActionResult(null);
    setActionError(null);
    try {
      const [view, availability] = await Promise.all([
        fetchProvider(id),
        fetchProviderAvailability(id),
      ]);
      setDetail({ view, availability });
    } catch (err) {
      setDetailError(errorMessage(err));
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    }
  }, [selectedId, loadDetail]);

  const runAction = async (
    label: string,
    fn: () => Promise<Record<string, unknown>>,
  ) => {
    if (!selectedId) return;
    setActing(true);
    setActionResult(null);
    setActionError(null);
    try {
      const res = await fn();
      await loadDetail(selectedId);
      await load();
      setActionResult(formatHumanResult(label, res));
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setActing(false);
    }
  };

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    setAdding(true);
    setAddError(null);
    try {
      const defaultName =
        addType === "mega"
          ? "MEGA Storage"
          : addType === "telegram"
            ? "Telegram Cloud"
            : addType === "gdrive"
              ? "Google Drive"
              : "WebDAV Storage";

      const payload: ConnectProviderPayload = {
        type: addType,
        name: addName.trim() || defaultName,
      };
      if (addType === "mega") {
        payload.email = addEmail.trim();
        payload.password = addPassword;
      } else if (addType === "telegram") {
        payload.bot_token = addBotToken.trim();
        payload.chat_id = addChatId.trim();
      } else if (addType === "gdrive") {
        payload.client_id = addClientId.trim();
        payload.client_secret = addClientSecret.trim();
        payload.refresh_token = addRefreshToken.trim();
      } else if (addType === "webdav") {
        payload.url = addWebdavUrl.trim();
        payload.username = addWebdavUser.trim();
        payload.password = addWebdavPassword;
      }

      const connected = await connectProvider(payload);
      setShowAddModal(false);
      setAddName("");
      setAddEmail("");
      setAddPassword("");
      setAddBotToken("");
      setAddChatId("");
      setAddClientId("");
      setAddClientSecret("");
      setAddRefreshToken("");
      setAddWebdavUrl("");
      setAddWebdavUser("");
      setAddWebdavPassword("");
      setNotice(`Akun ${connected.name} berhasil terhubung.`);
      await load();
      setSelectedId(connected.id);
    } catch (err) {
      setAddError(errorMessage(err));
    } finally {
      setAdding(false);
    }
  };

  const handleDisconnect = async (id: string) => {
    if (!window.confirm(`Yakin ingin memutuskan koneksi provider ${id}?`)) {
      return;
    }
    setActing(true);
    try {
      await disconnectProvider(id);
      setNotice(`Provider ${id} berhasil diputuskan.`);
      setSelectedId("local-hdd");
      await load();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setActing(false);
    }
  };

  return (
    <div className="space-y-6">
      <Section
        title="Provider penyimpanan"
        subtitle="Kelola penyimpanan lokal dan cloud. Hubungkan akun MEGA, Google Drive, Telegram, atau WebDAV langsung tanpa Rclone."
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowAddModal(true)}
              className={buttonPrimary}
            >
              + Tambah Akun Cloud
            </button>
            <button
              type="button"
              onClick={() => void load()}
              className={buttonSecondary}
            >
              Refresh
            </button>
          </div>
        }
      >
        {notice && (
          <div className="mb-4 rounded-xl border border-emerald-500/25 bg-emerald-950/30 p-3.5 text-sm text-emerald-200">
            {notice}
          </div>
        )}

        {loading && <Loading text="Memuat provider…" />}
        {error && !loading && (
          <ErrorBox message={error} onRetry={() => void load()} />
        )}
        {!loading && !error && providers.length === 0 && (
          <EmptyState text="Belum ada provider terdaftar." />
        )}
        {!loading && !error && providers.length > 0 && (
          <ul className="space-y-4">
            {providers.map((p) => {
              const usedRatio =
                p.total_bytes && p.used_bytes ? p.used_bytes / p.total_bytes : 0;
              return (
                <li
                  key={p.id}
                  className={`rounded-xl border p-5 transition-all ${
                    selectedId === p.id
                      ? "border-amber-500 ring-1 ring-amber-500/40 bg-[#18181c]"
                      : "border-[#28282e] bg-[#111113] hover:border-zinc-700"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => void loadDetail(p.id)}
                      className="text-left font-semibold text-amber-400 hover:text-amber-300 text-lg cursor-pointer flex items-center gap-2"
                    >
                      <span>{p.name}</span>
                      <span className="font-mono text-xs text-slate-400 font-normal">
                        ({p.id} · {p.type})
                      </span>
                    </button>
                    <div className="flex items-center gap-2">
                      <Badge status={p.status} label={providerStatusLabel(p.status)} />
                      {p.id !== "local-hdd" && (
                        <button
                          type="button"
                          onClick={() => void handleDisconnect(p.id)}
                          className="px-2.5 py-1 text-xs text-rose-400 hover:bg-rose-950/40 rounded-lg transition-colors border border-rose-500/20"
                          title="Putuskan akun cloud ini"
                        >
                          Putuskan
                        </button>
                      )}
                    </div>
                  </div>

                  <p className="mt-2 text-sm text-slate-300">
                    Kapasitas: {formatBytes(p.total_bytes)} total ·{" "}
                    {formatBytes(p.used_bytes)} terpakai · {formatBytes(p.free_bytes)}{" "}
                    sisa
                    {p.total_bytes === null &&
                      " (tidak diketahui: bukan unlimited)"}
                  </p>

                  {/* Horizontal Capacity Bar */}
                  {p.total_bytes !== null && p.used_bytes !== null && p.total_bytes > 0 ? (
                    <div className="mt-3">
                      <div className="mb-1 flex justify-between text-xs font-mono text-slate-400">
                        <span>{formatBytes(p.used_bytes)} dari {formatBytes(p.total_bytes)}</span>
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
                    <p className="mt-2 text-xs font-mono text-slate-400">
                      Kapasitas: tidak diketahui (bukan tak terbatas)
                    </p>
                  )}

                  <p className="mt-2 font-mono text-xs text-slate-400">
                    Terakhir online: {formatDate(p.last_seen_online)} · Health
                    check: {formatDate(p.last_health_check)}
                  </p>
                  {p.message && (
                    <p className="mt-1 text-sm text-amber-300">{p.message}</p>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      {/* Modal Tambah Akun Cloud */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-[#28282e] bg-[#18181c] p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#28282e] pb-3">
              <h3 className="text-lg font-semibold text-white">
                Tambah Akun Cloud
              </h3>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                Batal
              </button>
            </div>

            {/* Pilihan Provider */}
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <button
                type="button"
                onClick={() => setAddType("mega")}
                className={`py-2 px-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-all text-center ${
                  addType === "mega"
                    ? "border-rose-500 bg-rose-950/40 text-rose-300"
                    : "border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                MEGA (20 GB)
              </button>
              <button
                type="button"
                onClick={() => setAddType("gdrive")}
                className={`py-2 px-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-all text-center ${
                  addType === "gdrive"
                    ? "border-sky-500 bg-sky-950/40 text-sky-300"
                    : "border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                Google Drive
              </button>
              <button
                type="button"
                onClick={() => setAddType("telegram")}
                className={`py-2 px-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-all text-center ${
                  addType === "telegram"
                    ? "border-cyan-500 bg-cyan-950/40 text-cyan-300"
                    : "border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                Telegram
              </button>
              <button
                type="button"
                onClick={() => setAddType("webdav")}
                className={`py-2 px-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-all text-center ${
                  addType === "webdav"
                    ? "border-amber-500 bg-amber-950/40 text-amber-300"
                    : "border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                WebDAV / NAS
              </button>
            </div>

            <form onSubmit={(e) => void handleConnect(e)} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Nama Label Penyimpanan
                </label>
                <input
                  type="text"
                  required
                  placeholder={
                    addType === "mega"
                      ? "contoh: Akun Mega Utama"
                      : addType === "gdrive"
                        ? "contoh: Google Drive Kerja"
                        : addType === "telegram"
                          ? "contoh: Telegram Arsip Pribadi"
                          : "contoh: Nextcloud Rumah"
                  }
                  value={addName}
                  onChange={(e) => setAddName(e.target.value)}
                  className={`w-full ${inputClass}`}
                />
              </div>

              {addType === "mega" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Email Akun MEGA
                    </label>
                    <input
                      type="email"
                      required
                      placeholder="email@domain.com"
                      value={addEmail}
                      onChange={(e) => setAddEmail(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Password Akun MEGA
                    </label>
                    <input
                      type="password"
                      required
                      placeholder="Password akun MEGA"
                      value={addPassword}
                      onChange={(e) => setAddPassword(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <p className="text-xs text-slate-400 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
                    Kredensial disimpan lokal di database laptop Anda (data/nexcloud.db). NexCloud langsung terhubung ke API MEGA tanpa perantara.
                  </p>
                </>
              )}

              {addType === "gdrive" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      OAuth Client ID
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="contoh: 123456789-abc.apps.googleusercontent.com"
                      value={addClientId}
                      onChange={(e) => setAddClientId(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      OAuth Client Secret
                    </label>
                    <input
                      type="password"
                      required
                      placeholder="Client secret OAuth Google Cloud Console"
                      value={addClientSecret}
                      onChange={(e) => setAddClientSecret(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Refresh Token (atau Access Token)
                    </label>
                    <input
                      type="password"
                      required
                      placeholder="1//04... (token refresh offline OAuth)"
                      value={addRefreshToken}
                      onChange={(e) => setAddRefreshToken(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <p className="text-xs text-slate-400 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
                    Kredensial disimpan lokal di database SQLite laptop Anda. NexCloud melakukan streaming langsung ke Google Drive API v3 dengan auto refresh token.
                  </p>
                </>
              )}

              {addType === "telegram" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Bot Token (dari @BotFather)
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="contoh: 123456789:ABCdefGhIJKlmNoPqR"
                      value={addBotToken}
                      onChange={(e) => setAddBotToken(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Chat ID / Channel ID Pribadi
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="contoh: -100123456789 atau user ID Anda"
                      value={addChatId}
                      onChange={(e) => setAddChatId(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <p className="text-xs text-slate-400 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
                    Berkas akan disimpan aman sebagai dokumen di channel atau chat Telegram pribadi Anda dengan kapasitas tanpa batas.
                  </p>
                </>
              )}

              {addType === "webdav" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Server Endpoint URL (WebDAV)
                    </label>
                    <input
                      type="url"
                      required
                      placeholder="https://cloud.domain.com/remote.php/dav/files/user"
                      value={addWebdavUrl}
                      onChange={(e) => setAddWebdavUrl(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Username (opsional bila publik)
                    </label>
                    <input
                      type="text"
                      placeholder="Username akun WebDAV"
                      value={addWebdavUser}
                      onChange={(e) => setAddWebdavUser(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">
                      Password / App Password
                    </label>
                    <input
                      type="password"
                      placeholder="Password atau App Token"
                      value={addWebdavPassword}
                      onChange={(e) => setAddWebdavPassword(e.target.value)}
                      className={`w-full ${inputClass}`}
                    />
                  </div>
                  <p className="text-xs text-slate-400 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
                    Kompatibel dengan Nextcloud, ownCloud, Koofr, Box, Yandex Disk, atau NAS lokal via protokol standar WebDAV.
                  </p>
                </>
              )}

              {addError && <ErrorBox message={addError} />}

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className={buttonSecondary}
                  disabled={adding}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  disabled={adding}
                  className={buttonPrimary}
                >
                  {adding ? "Menghubungkan & Memverifikasi…" : "Hubungkan Akun"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selectedId && (
        <Section
          title={`Detail provider: ${selectedId}`}
          subtitle="Status tersimpan (per health check terakhir) + hitungan freshness. Gunakan Health check untuk refresh live."
        >
          {detailLoading && <Loading text="Memuat detail…" />}
          {detailError && !detailLoading && (
            <ErrorBox
              message={detailError}
              onRetry={() => void loadDetail(selectedId)}
            />
          )}
          {detail && !detailLoading && (
            <div className="space-y-5">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-base sm:grid-cols-3">
                <div>
                  <dt className="text-slate-400 text-sm">Status</dt>
                  <dd className="mt-1">
                    <Badge
                      status={detail.view.status}
                      label={providerStatusLabel(detail.view.status)}
                    />
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">Aktif</dt>
                  <dd className="mt-1 font-mono text-slate-200">
                    {detail.view.enabled ? "Ya" : "Tidak"}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">Prioritas routing</dt>
                  <dd className="mt-1 font-mono text-slate-200">{detail.view.priority}</dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">File terindeks</dt>
                  <dd className="mt-1 font-mono text-slate-200">
                    {detail.availability.files_total}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">File segar / stale</dt>
                  <dd className="mt-1 font-mono text-slate-200">
                    {detail.availability.files_fresh} /{" "}
                    {detail.availability.files_stale}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">Tersedia / offline / hilang</dt>
                  <dd className="mt-1 font-mono text-slate-200">
                    {detail.availability.files_available} /{" "}
                    {detail.availability.files_offline} /{" "}
                    {detail.availability.files_missing}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400 text-sm">Data per</dt>
                  <dd className="mt-1 font-mono text-xs text-slate-400">
                    {formatDate(detail.availability.as_of ?? null)}
                  </dd>
                </div>
              </dl>

              <div className="flex flex-wrap gap-3 pt-2">
                <button
                  type="button"
                  disabled={acting}
                  onClick={() =>
                    void runAction("Health check", () =>
                      postProviderHealthCheck(selectedId),
                    )
                  }
                  className={buttonSecondary}
                >
                  Health check
                </button>
                <button
                  type="button"
                  disabled={acting}
                  onClick={() =>
                    void runAction("Reconcile", () =>
                      postProviderReconcile(selectedId),
                    )
                  }
                  className={buttonSecondary}
                >
                  Reconcile
                </button>
              </div>
              <p className="text-xs text-slate-400">
                Health check: refresh status live; bila provider baru saja
                kembali online, rekonsiliasi incremental jalan otomatis.
                Reconcile: rekonsiliasi eksplisit: menjawab 503 bila
                provider masih offline.
              </p>

              {actionResult && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/40 p-4 text-base text-emerald-200">
                  {actionResult}
                </div>
              )}
              {actionError && (
                <ErrorBox message={actionError} />
              )}
            </div>
          )}
        </Section>
      )}
    </div>
  );
}
