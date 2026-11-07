import { useState } from "react";
import { login, setupPassword } from "../lib/api";
import { errorMessage } from "../lib/format";
import { buttonPrimary, inputClass } from "./ui";

/** Layar login / setup password pertama kali (Phase 8).
 *
 * Mode setup: password diatur sekali dan tidak bisa diubah dari layar ini.
 * Mode login: password salah menampilkan pesan generik dari backend;
 * setelah 5 gagal beruntun backend mengunci sementara (429).
 */
export default function LoginPage({
  setupRequired,
  onSuccess,
}: {
  setupRequired: boolean;
  onSuccess: () => void;
}) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [doneSetup, setDoneSetup] = useState(false);

  const isSetup = setupRequired && !doneSetup;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (isSetup) {
      if (password.length < 12) {
        setError("Password minimal 12 karakter.");
        return;
      }
      if (password !== confirm) {
        setError("Konfirmasi password tidak cocok.");
        return;
      }
    }
    setBusy(true);
    try {
      if (isSetup) {
        await setupPassword(password);
        setDoneSetup(true);
        setPassword("");
        setConfirm("");
      } else {
        await login(password);
        onSuccess();
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-xl border border-[#28282e] bg-[#18181c] p-6 sm:p-7 shadow-sm">
      {/* Node Rail Motif & Monogram N */}
      <div className="mb-5 flex items-center gap-3 border-b border-[#28282e] pb-4">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          className="w-8 h-8 text-amber-500 shrink-0"
          aria-hidden="true"
        >
          <path
            d="M5 19V5l14 14V5"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="5" cy="5" r="2.5" fill="currentColor" />
          <circle cx="19" cy="19" r="2.5" fill="currentColor" />
        </svg>
        <div>
          <span className="text-xl font-bold tracking-tight text-white block">
            NexCloud
          </span>
          <span className="text-xs text-zinc-400 font-mono">
            Personal Storage Node
          </span>
        </div>
      </div>

      <h2 className="text-xl font-semibold text-white">
        {isSetup ? "Atur password pertama kali" : "Masuk ke NexCloud"}
      </h2>
      <p className="mt-1.5 text-sm leading-relaxed text-zinc-400">
        {isSetup
          ? "Backend ini belum punya password. Password disimpan sebagai hash Argon2id di database lokal (bukan plaintext) dan hanya bisa diatur sekali dari sini. Setelah 5 percobaan login gagal, login dikunci sementara."
          : doneSetup
            ? "Password sudah diatur. Masuk dengan password yang baru dibuat."
            : "Masukkan password untuk mengakses file dan provider Anda."}
      </p>

      <form onSubmit={(e) => void submit(e)} className="mt-5 space-y-4">
        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label
              className="block text-sm text-zinc-300 font-medium"
              htmlFor="auth-password"
            >
              Password
            </label>
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="text-sm text-amber-400 hover:text-amber-300 focus-visible:outline-none focus-visible:underline cursor-pointer"
            >
              {showPassword ? "Sembunyikan" : "Lihat"}
            </button>
          </div>
          <input
            id="auth-password"
            type={showPassword ? "text" : "password"}
            autoComplete={isSetup ? "new-password" : "current-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={`${inputClass} w-full`}
            placeholder={isSetup ? "Minimal 12 karakter" : "Password Anda"}
          />
          {isSetup && password.length > 0 && (
            <p className={`mt-1.5 text-sm ${password.length >= 12 ? "text-emerald-400" : "text-amber-400"}`}>
              {password.length >= 12
                ? `Panjang mencukupi (${password.length} karakter)`
                : `Panjang: ${password.length} / 12 karakter (minimal 12)`}
            </p>
          )}
        </div>

        {isSetup && (
          <div>
            <label
              className="mb-1.5 block text-sm text-slate-300 font-medium"
              htmlFor="auth-password-confirm"
            >
              Konfirmasi password
            </label>
            <input
              id="auth-password-confirm"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              className={`${inputClass} w-full`}
              placeholder="Ulangi password"
            />
            {confirm.length > 0 && (
              <p className={`mt-1.5 text-sm ${confirm === password ? "text-emerald-400" : "text-amber-400"}`}>
                {confirm === password ? "Password cocok" : "Password belum cocok"}
              </p>
            )}
          </div>
        )}

        {error && (
          <p role="alert" className="rounded-lg border border-rose-500/30 bg-rose-950/30 p-3 text-sm text-rose-200">
            {error}
          </p>
        )}

        <button type="submit" disabled={busy} className={`${buttonPrimary} w-full py-2.5 mt-2`}>
          {busy
            ? "Memproses…"
            : isSetup
              ? "Simpan password"
              : "Masuk"}
        </button>
      </form>
    </div>
  );
}
