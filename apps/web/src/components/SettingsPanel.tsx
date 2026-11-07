import { useCallback, useEffect, useState } from "react";
import {
  changePassword,
  fetchProviders,
  fetchRoutingDecision,
  fetchRoutingRules,
  saveRoutingRules,
  type ProviderView,
  type RoutingDecision,
  type RoutingRules,
} from "../lib/api";
import { errorMessage, formatBytes } from "../lib/format";
import {
  EmptyState,
  ErrorBox,
  Loading,
  Section,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "./ui";

export default function SettingsPanel() {
  const [providers, setProviders] = useState<ProviderView[]>([]);
  const [rules, setRules] = useState<RoutingRules | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const [defaultProvider, setDefaultProvider] = useState("");
  const [minFree, setMinFree] = useState("0");
  const [priorities, setPriorities] = useState<Record<string, string>>({});

  const [previewSize, setPreviewSize] = useState("");
  const [previewProvider, setPreviewProvider] = useState("");
  const [decision, setDecision] = useState<RoutingDecision | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  // Phase 8: ganti password. Berhasil → semua sesi dicabut backend
  // (termasuk sesi ini), jadi pengguna harus login ulang.
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [changing, setChanging] = useState(false);
  const [passwordNotice, setPasswordNotice] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);

  const change = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordNotice(null);
    if (newPassword.length < 12) {
      setPasswordNotice({
        ok: false,
        text: "Password baru minimal 12 karakter.",
      });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordNotice({
        ok: false,
        text: "Konfirmasi password baru tidak cocok.",
      });
      return;
    }
    setChanging(true);
    try {
      await changePassword(currentPassword, newPassword);
      setPasswordNotice({
        ok: true,
        text: "Password diganti. Semua sesi dicabut: silakan masuk lagi dengan password baru.",
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPasswordNotice({ ok: false, text: errorMessage(err) });
    } finally {
      setChanging(false);
    }
  };

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [rulesRes, providersRes] = await Promise.all([
        fetchRoutingRules(),
        fetchProviders(),
      ]);
      setRules(rulesRes);
      setProviders(providersRes.providers);
      setDefaultProvider(rulesRes.default_provider_id ?? "");
      setMinFree(String(rulesRes.min_free_bytes));
      const pri: Record<string, string> = {};
      for (const [id, value] of Object.entries(rulesRes.provider_priorities)) {
        pri[id] = String(value);
      }
      setPriorities(pri);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const parsedPriorities: Record<string, number> = {};
      for (const [id, raw] of Object.entries(priorities)) {
        const n = Number(raw);
        if (!Number.isInteger(n)) {
          throw new Error(`Prioritas ${id} harus bilangan bulat.`);
        }
        parsedPriorities[id] = n;
      }
      const saved = await saveRoutingRules({
        default_provider_id: defaultProvider || null,
        default_provider_id_set: true,
        min_free_bytes: Number(minFree),
        provider_priorities: parsedPriorities,
      });
      setRules(saved);
      setNotice({ ok: true, text: "Aturan routing tersimpan." });
    } catch (err) {
      setNotice({ ok: false, text: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  const preview = async () => {
    setPreviewing(true);
    setPreviewError(null);
    setDecision(null);
    try {
      const size = previewSize.trim() === "" ? undefined : Number(previewSize);
      if (size !== undefined && (!Number.isInteger(size) || size < 0)) {
        throw new Error("Ukuran harus bilangan bulat ≥ 0.");
      }
      const res = await fetchRoutingDecision({
        sizeBytes: size,
        providerId: previewProvider || undefined,
      });
      setDecision(res);
    } catch (err) {
      setPreviewError(errorMessage(err));
    } finally {
      setPreviewing(false);
    }
  };

  return (
    <div className="space-y-5">
      <Section
        title="Pengaturan routing"
        subtitle="Aturan routing hybrid: otomatis (default) + manual override saat upload. Kapasitas yang tidak diketahui tidak pernah dianggap unlimited: provider tanpa info kapasitas dilewati routing otomatis."
      >
        {loading && <Loading text="Memuat aturan routing…" />}
        {error && !loading && (
          <ErrorBox message={error} onRetry={() => void load()} />
        )}
        {!loading && !error && rules && (
          <form onSubmit={(e) => void save(e)} className="space-y-4">
            <div>
              <label
                className="mb-1 block text-sm text-slate-400"
                htmlFor="routing-default"
              >
                Provider default (preferensi; bila tidak eligible, scoring
                jalan seperti biasa)
              </label>
              <select
                id="routing-default"
                value={defaultProvider}
                onChange={(e) => setDefaultProvider(e.target.value)}
                className={`${inputClass} w-full sm:w-80`}
              >
                <option value="">Tidak ada (sepenuhnya otomatis)</option>
                {providers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.status})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                className="mb-1 block text-sm text-slate-400"
                htmlFor="routing-minfree"
              >
                Cadangan ruang kosong minimum (byte): provider dengan sisa
                di bawah ini tidak dipilih otomatis
              </label>
              <input
                id="routing-minfree"
                type="number"
                min={0}
                value={minFree}
                onChange={(e) => setMinFree(e.target.value)}
                className={`${inputClass} w-full sm:w-80`}
              />
            </div>
            <div>
              <p className="mb-2 text-sm text-slate-400">
                Prioritas per provider (lebih tinggi = lebih diprioritaskan;
                skor = prioritas × 1000 + rasio ruang kosong × 100 − penalti)
              </p>
              {providers.length === 0 ? (
                <EmptyState text="Belum ada provider." />
              ) : (
                <ul className="space-y-2">
                  {providers.map((p) => (
                    <li key={p.id} className="flex items-center gap-3">
                      <span className="w-48 truncate text-sm">{p.name}</span>
                      <input
                        aria-label={`Prioritas ${p.name}`}
                        type="number"
                        value={priorities[p.id] ?? "0"}
                        onChange={(e) =>
                          setPriorities((prev) => ({
                            ...prev,
                            [p.id]: e.target.value,
                          }))
                        }
                        className={`${inputClass} w-28`}
                      />
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={saving} className={buttonPrimary}>
                {saving ? "Menyimpan…" : "Simpan aturan"}
              </button>
              <button
                type="button"
                onClick={() => void load()}
                className={buttonSecondary}
              >
                Muat ulang
              </button>
            </div>
            {notice && (
              <div
                className={`rounded-lg border p-3 text-sm ${
                  notice.ok
                    ? "border-emerald-700 bg-emerald-950/50 text-emerald-200"
                    : "border-red-700 bg-red-950/50 text-red-200"
                }`}
              >
                {notice.text}
              </div>
            )}
          </form>
        )}
      </Section>

      <Section
        title="Preview keputusan routing"
        subtitle="Lihat provider mana yang akan dipilih upload: tanpa benar-benar mengupload. Preview juga dicatat di audit log backend (preview: true)."
      >
        <div className="flex flex-wrap gap-2">
          <input
            aria-label="Ukuran file (byte)"
            type="number"
            min={0}
            value={previewSize}
            onChange={(e) => setPreviewSize(e.target.value)}
            placeholder="Ukuran file (byte, opsional)"
            className={`${inputClass} min-w-48 flex-1 sm:flex-none sm:w-64`}
          />
          <select
            aria-label="Override provider preview"
            value={previewProvider}
            onChange={(e) => setPreviewProvider(e.target.value)}
            className={inputClass}
          >
            <option value="">Otomatis</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} (manual override)
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void preview()}
            disabled={previewing}
            className={buttonPrimary}
          >
            {previewing ? "Menghitung…" : "Lihat keputusan"}
          </button>
        </div>
        {previewError && (
          <div className="mt-3">
            <ErrorBox message={previewError} />
          </div>
        )}
        {previewing && <Loading text="Menghitung keputusan…" />}
        {!previewing && decision && (
          <div className="mt-4 space-y-3">
            <p className="text-sm">
              Mode:{" "}
              <span className="font-medium">
                {decision.mode === "automatic" ? "Otomatis" : "Manual override"}
              </span>{" "}
              · Provider terpilih:{" "}
              <span className="font-mono font-medium">
                {decision.provider_id ?? "tidak ada yang eligible"}
              </span>
            </p>
            <p className="text-sm text-slate-400">{decision.reason}</p>
            {decision.candidates.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-700 text-slate-400">
                    <th className="py-2 pr-3 font-medium">Provider</th>
                    <th className="py-2 pr-3 font-medium">Eligible</th>
                    <th className="py-2 pr-3 font-medium">Skor</th>
                    <th className="py-2 pr-3 font-medium">Sisa</th>
                    <th className="py-2 font-medium">Alasan</th>
                  </tr>
                </thead>
                <tbody>
                  {decision.candidates.map((c) => (
                    <tr key={c.provider_id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                      <td className="py-2 pr-3 font-mono">{c.provider_id}</td>
                      <td className="py-2 pr-3">
                        {c.eligible ? "Ya" : "Tidak"}
                      </td>
                      <td className="py-2 pr-3 font-mono">
                        {c.score === null ? "0" : c.score.toFixed(1)}
                      </td>
                      <td className="py-2 pr-3 font-mono">
                        {formatBytes(c.free_bytes)}
                      </td>
                      <td className="py-2 text-xs text-slate-400">
                        {c.reasons.join("; ") || "Tidak ada"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          </div>
        )}
      </Section>

      <Section
        title="Ganti password"
        subtitle="Password lama harus benar. Setelah diganti, semua sesi login dicabut (termasuk sesi ini), jadi Anda harus masuk lagi dengan password baru."
      >
        <form onSubmit={(e) => void change(e)} className="space-y-4">
          <div>
            <label
              className="mb-1 block text-sm text-slate-400"
              htmlFor="pw-current"
            >
              Password saat ini
            </label>
            <input
              id="pw-current"
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className={`${inputClass} w-full sm:w-80`}
            />
          </div>
          <div>
            <label
              className="mb-1 block text-sm text-slate-400"
              htmlFor="pw-new"
            >
              Password baru (minimal 12 karakter)
            </label>
            <input
              id="pw-new"
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className={`${inputClass} w-full sm:w-80`}
            />
          </div>
          <div>
            <label
              className="mb-1 block text-sm text-slate-400"
              htmlFor="pw-confirm"
            >
              Konfirmasi password baru
            </label>
            <input
              id="pw-confirm"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className={`${inputClass} w-full sm:w-80`}
            />
          </div>
          <button type="submit" disabled={changing} className={buttonPrimary}>
            {changing ? "Mengganti…" : "Ganti password"}
          </button>
          {passwordNotice && (
            <div
              className={`rounded-lg border p-3 text-sm ${
                passwordNotice.ok
                  ? "border-emerald-700 bg-emerald-950/50 text-emerald-200"
                  : "border-red-700 bg-red-950/50 text-red-200"
              }`}
            >
              {passwordNotice.text}
            </div>
          )}
        </form>
      </Section>
    </div>
  );
}
