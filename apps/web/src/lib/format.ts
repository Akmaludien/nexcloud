/** Format tampilan : tanpa data palsu, nilai null/unknown selalu
 * ditampilkan sebagai "tidak diketahui", bukan ditebak. */

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "tidak diketahui";
  if (bytes < 0) return "tidak diketahui";
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const shown = value >= 100 || Number.isInteger(value) ? Math.round(value) : value.toFixed(1);
  return `${shown} ${units[unit]}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "Belum pernah";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Label Indonesia untuk status provider (PRD §7.1). */
export function providerStatusLabel(status: string): string {
  switch (status) {
    case "online":
      return "Online";
    case "offline":
      return "Offline";
    case "degraded":
      return "Terganggu";
    case "auth_required":
      return "Butuh login ulang";
    case "unknown":
      return "Belum diketahui";
    default:
      return status;
  }
}

/** Label Indonesia untuk freshness metadata (PRD §7.2). */
export function freshnessLabel(freshness: string): string {
  switch (freshness) {
    case "fresh":
      return "Segar";
    case "stale":
      return "Stale (cache)";
    case "unknown":
      return "Belum diketahui";
    default:
      return freshness;
  }
}

/** Label Indonesia untuk availability file (PRD §7.2). */
export function availabilityLabel(availability: string): string {
  switch (availability) {
    case "available":
      return "Tersedia";
    case "offline":
      return "Offline (cache)";
    case "unverified":
      return "Belum terverifikasi";
    case "missing":
      return "Hilang";
    case "pending":
      return "Menunggu transfer";
    default:
      return availability;
  }
}

/** Label Indonesia untuk status transfer (PRD §7.3). */
export function transferStatusLabel(status: string): string {
  switch (status) {
    case "pending":
      return "Menunggu";
    case "in_progress":
      return "Sedang berjalan";
    case "verifying":
      return "Verifikasi";
    case "completed":
      return "Selesai";
    case "failed":
      return "Gagal";
    case "interrupted":
      return "Terputus";
    case "paused":
      return "Dijeda";
    case "cancelled":
      return "Dibatalkan";
    default:
      return status;
  }
}

/** Label Indonesia untuk jenis transfer. */
export function transferTypeLabel(type: string): string {
  switch (type) {
    case "upload":
      return "Upload";
    case "download":
      return "Download";
    case "rename":
      return "Rename";
    case "move":
      return "Pindah";
    case "copy":
      return "Salin";
    case "delete":
      return "Hapus";
    case "create_folder":
      return "Buat folder";
    default:
      return type;
  }
}

/** Warna badge (kelas Tailwind) per status : satu sumber kebenaran
 * supaya "offline" tidak pernah tampil hijau di satu halaman dan
 * abu-abu di halaman lain. */
export function statusTone(status: string): string {
  switch (status) {
    case "online":
    case "available":
    case "fresh":
    case "completed":
      return "bg-emerald-900/60 text-emerald-300 border-emerald-700";
    case "offline":
    case "missing":
    case "failed":
    case "interrupted":
      return "bg-red-900/60 text-red-300 border-red-700";
    case "degraded":
    case "stale":
    case "unverified":
    case "pending":
    case "paused":
      return "bg-amber-900/60 text-amber-300 border-amber-700";
    case "in_progress":
    case "verifying":
      return "bg-sky-900/60 text-sky-300 border-sky-700";
    case "unknown":
    case "cancelled":
    default:
      return "bg-slate-800 text-slate-300 border-slate-600";
  }
}

/** Pesan error yang ramah dari ApiError / Error biasa. */
export function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message;
  return String(err);
}

/** Label ringkas tipe file berdasarkan ekstensi. */
export function fileIcon(name: string): string {
  const dot = name.lastIndexOf(".");
  if (dot === -1) return "DOC";
  const ext = name.slice(dot + 1).toLowerCase();
  switch (ext) {
    case "png":
    case "jpg":
    case "jpeg":
    case "gif":
    case "webp":
    case "svg":
    case "bmp":
    case "ico":
      return "IMG";
    case "mp4":
    case "mkv":
    case "avi":
    case "mov":
    case "webm":
      return "VID";
    case "mp3":
    case "wav":
    case "flac":
    case "ogg":
    case "m4a":
      return "AUD";
    case "zip":
    case "rar":
    case "7z":
    case "tar":
    case "gz":
      return "ZIP";
    case "pdf":
      return "PDF";
    case "doc":
    case "docx":
    case "odt":
    case "rtf":
      return "TXT";
    case "xls":
    case "xlsx":
    case "csv":
      return "DATA";
    case "ppt":
    case "pptx":
      return "PRES";
    case "py":
    case "js":
    case "ts":
    case "tsx":
    case "jsx":
    case "html":
    case "css":
    case "json":
    case "sql":
    case "sh":
    case "bat":
    case "ps1":
      return "CODE";
    default:
      return "FILE";
  }
}

