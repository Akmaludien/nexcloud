import { useCallback, useEffect, useState } from "react";
import {
  cancelTransfer,
  fetchTransfers,
  retryTransfer,
  type TransferItem,
  type TransfersList,
} from "../lib/api";
import {
  errorMessage,
  formatBytes,
  formatDate,
  transferStatusLabel,
  transferTypeLabel,
} from "../lib/format";
import {
  Badge,
  EmptyState,
  ErrorBox,
  Loading,
  Section,
  buttonSecondary,
  inputClass,
} from "./ui";

const PAGE_SIZE = 50;

const STATUS_OPTIONS = [
  "",
  "pending",
  "in_progress",
  "verifying",
  "completed",
  "failed",
  "cancelled",
  "interrupted",
  "paused",
];

const TYPE_OPTIONS = [
  "",
  "upload",
  "download",
  "rename",
  "move",
  "copy",
  "delete",
  "create_folder",
];

export default function TransfersPanel() {
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<TransfersList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTransfers({
        status: statusFilter || undefined,
        transferType: typeFilter || undefined,
        limit: PAGE_SIZE,
        offset,
      });
      setData(res);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, typeFilter, offset]);

  useEffect(() => {
    void load();
  }, [load]);

  const runAction = async (
    transfer: TransferItem,
    action: "retry" | "cancel",
  ) => {
    setBusyId(transfer.id);
    setNotice(null);
    try {
      const row =
        action === "retry"
          ? await retryTransfer(transfer.id)
          : await cancelTransfer(transfer.id);
      setNotice({
        ok: true,
        text:
          action === "retry"
            ? `Retry berhasil: transfer baru ${row.id} berstatus ${transferStatusLabel(row.status)}. Baris gagal lama tetap tersimpan sebagai riwayat.`
            : `Transfer dibatalkan (status: ${transferStatusLabel(row.status)}).`,
      });
      await load();
    } catch (err) {
      setNotice({ ok: false, text: errorMessage(err) });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Section
      title="Transfer"
      subtitle="Riwayat operasi file. Retry menjalankan percobaan baru (baris gagal lama tetap ada); upload/download tidak bisa di-retry server-side: ulangi dari klien."
      actions={
        <button type="button" onClick={() => void load()} className={buttonSecondary}>
          Refresh
        </button>
      }
    >
      <div className="flex flex-wrap gap-3">
        <select
          aria-label="Filter status transfer"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setOffset(0);
          }}
          className={inputClass}
        >
          <option value="">Semua status</option>
          {STATUS_OPTIONS.filter(Boolean).map((s) => (
            <option key={s} value={s}>
              {transferStatusLabel(s)}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter jenis transfer"
          value={typeFilter}
          onChange={(e) => {
            setTypeFilter(e.target.value);
            setOffset(0);
          }}
          className={inputClass}
        >
          <option value="">Semua jenis</option>
          {TYPE_OPTIONS.filter(Boolean).map((t) => (
            <option key={t} value={t}>
              {transferTypeLabel(t)}
            </option>
          ))}
        </select>
      </div>

      {notice && (
        <div
          className={`mt-4 rounded-xl border p-3.5 text-base ${
            notice.ok
              ? "border-emerald-500/30 bg-emerald-950/40 text-emerald-200"
              : "border-rose-500/30 bg-rose-950/40 text-rose-200"
          }`}
        >
          {notice.text}
        </div>
      )}

      <div className="mt-5">
        {loading && <Loading text="Memuat transfer…" />}
        {error && !loading && (
          <ErrorBox message={error} onRetry={() => void load()} />
        )}
        {!loading && !error && data && (
          <>
            {data.items.length === 0 ? (
              <EmptyState text="Belum ada transfer. Lakukan upload, rename, atau operasi file lain dulu." />
            ) : (
              <ul className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-950">
                {data.items.map((t) => {
                  const canRetry = ["failed", "interrupted", "cancelled"].includes(
                    t.status,
                  );
                  const canCancel = ["pending", "paused"].includes(t.status);
                  return (
                    <li key={t.id} className="p-4 sm:p-5 hover:bg-slate-900/60 transition-colors">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span className="font-semibold text-white text-base">
                          {transferTypeLabel(t.transfer_type)}
                        </span>
                        <Badge status={t.status} label={transferStatusLabel(t.status)} />
                        {t.verification_status && (
                          <span className="font-mono text-xs text-slate-400">
                            verifikasi: {t.verification_status}
                          </span>
                        )}
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-sm text-slate-400">
                        <span>
                          {t.source_provider_id}
                          {t.destination_provider_id
                            ? ` → ${t.destination_provider_id}`
                            : ""}
                        </span>
                        <span>
                          {formatBytes(t.bytes_transferred)}
                          {t.total_bytes !== null
                            ? ` / ${formatBytes(t.total_bytes)}`
                            : ""}
                        </span>
                        <span>{formatDate(t.created_at)}</span>
                      </div>
                      {t.error_message && (
                        <p className="mt-2 text-sm text-rose-300 font-mono">
                          Error: {t.error_message}
                        </p>
                      )}
                      <div className="mt-3 flex gap-2">
                        <button
                          type="button"
                          disabled={!canRetry || busyId === t.id}
                          title={
                            !canRetry
                              ? "Hanya transfer failed / interrupted / cancelled yang bisa di-retry"
                              : undefined
                          }
                          onClick={() => void runAction(t, "retry")}
                          className={buttonSecondary}
                        >
                          Retry
                        </button>
                        {canCancel && (
                          <button
                            type="button"
                            disabled={busyId === t.id}
                            onClick={() => void runAction(t, "cancel")}
                            className={buttonSecondary}
                          >
                            Batalkan
                          </button>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}

            {/* Pagination Controls */}
            {data.total > PAGE_SIZE && (
              <div className="mt-5 flex items-center justify-between text-sm text-slate-400">
                <span>
                  Menampilkan {offset + 1} - {Math.min(offset + PAGE_SIZE, data.total)} dari {data.total} transfer
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                    className={buttonSecondary}
                  >
                    Sebelumnya
                  </button>
                  <button
                    type="button"
                    disabled={offset + PAGE_SIZE >= data.total}
                    onClick={() => setOffset((o) => o + PAGE_SIZE)}
                    className={buttonSecondary}
                  >
                    Berikutnya
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </Section>
  );
}
