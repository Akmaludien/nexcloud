import { useCallback, useEffect, useState, type ReactNode } from "react";
import Dashboard from "./components/Dashboard";
import FileBrowser from "./components/FileBrowser";
import LoginPage from "./components/LoginPage";
import ProvidersPanel from "./components/ProvidersPanel";
import SearchPanel from "./components/SearchPanel";
import SettingsPanel from "./components/SettingsPanel";
import TransfersPanel from "./components/TransfersPanel";
import {
  fetchAuthSession,
  logout,
  onUnauthorized,
  type Capabilities,
  type Health,
} from "./lib/api";

type Tab = "dashboard" | "files" | "search" | "providers" | "transfers" | "settings";

interface TabItem {
  id: Tab;
  label: string;
  renderIcon: () => ReactNode;
}

const TABS: TabItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    renderIcon: () => (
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
        <rect x="3" y="3" width="7" height="9" />
        <rect x="14" y="3" width="7" height="5" />
        <rect x="14" y="12" width="7" height="9" />
        <rect x="3" y="16" width="7" height="5" />
      </svg>
    ),
  },
  {
    id: "files",
    label: "File",
    renderIcon: () => (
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
        <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    id: "search",
    label: "Cari",
    renderIcon: () => (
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
        <circle cx="11" cy="11" r="8" />
        <line x1="21" y1="21" x2="16.65" y2="16.65" />
      </svg>
    ),
  },
  {
    id: "providers",
    label: "Provider",
    renderIcon: () => (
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
        <rect x="2" y="2" width="20" height="8" rx="2" ry="2" />
        <rect x="2" y="14" width="20" height="8" rx="2" ry="2" />
        <line x1="6" y1="6" x2="6.01" y2="6" />
        <line x1="6" y1="18" x2="6.01" y2="18" />
      </svg>
    ),
  },
  {
    id: "transfers",
    label: "Transfer",
    renderIcon: () => (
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
        <polyline points="17 1 21 5 17 9" />
        <path d="M3 5h18" />
        <polyline points="7 23 3 19 7 15" />
        <path d="M21 19H3" />
      </svg>
    ),
  },
  {
    id: "settings",
    label: "Pengaturan",
    renderIcon: () => (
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
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
      </svg>
    ),
  },
];

type ShellState =
  | { kind: "loading" }
  | { kind: "auth"; setupRequired: boolean }
  | { kind: "online"; health: Health; capabilities: Capabilities }
  | { kind: "offline"; error: string };

export default function App() {
  const [shell, setShell] = useState<ShellState>({ kind: "loading" });
  const [tab, setTab] = useState<Tab>("dashboard");

  const refresh = useCallback(async () => {
    setShell({ kind: "loading" });
    try {
      const auth = await fetchAuthSession();
      if (auth.setup_required) {
        setShell({ kind: "auth", setupRequired: true });
        return;
      }
      if (!auth.authenticated) {
        setShell({ kind: "auth", setupRequired: false });
        return;
      }
      const [hRes, cRes] = await Promise.all([
        fetch("/api/v1/system/health", { credentials: "include" }),
        fetch("/api/v1/system/capabilities", { credentials: "include" }),
      ]);
      if (!hRes.ok || !cRes.ok) {
        throw new Error(`HTTP ${hRes.status}/${cRes.status} saat membaca status`);
      }
      const [health, capabilities] = (await Promise.all([
        hRes.json(),
        cRes.json(),
      ])) as [Health, Capabilities];
      setShell({ kind: "online", health, capabilities });
    } catch (err) {
      setShell({
        kind: "offline",
        error: err instanceof Error ? err.message : String(err),
      });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    onUnauthorized(() =>
      setShell((prev) =>
        prev.kind === "online" ? { kind: "auth", setupRequired: false } : prev,
      ),
    );
    return () => onUnauthorized(null);
  }, []);

  const handleLogout = async () => {
    try {
      await logout();
    } finally {
      setTab("dashboard");
      void refresh();
    }
  };

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* HEADER BAR */}
      <header className="border-b border-slate-800 bg-slate-900 sticky top-0 z-30 shadow-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div>
            <div className="flex items-center gap-2.5">
              {/* Monogram N Logo */}
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="w-7 h-7 text-amber-500 shrink-0"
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
              <h1 className="text-2xl font-bold tracking-tight text-white">
                NexCloud
              </h1>
              <span className="text-xs px-2 py-0.5 rounded border border-[#28282e] bg-[#18181c] text-zinc-300 font-mono">
                Personal
              </span>
              <span className="text-xs px-2 py-0.5 rounded bg-[#18181c] text-zinc-400 font-mono">
                v0.8.2
              </span>
            </div>
            <p className="text-sm text-zinc-400 mt-1">
              Personal distributed storage aggregator
              {shell.kind === "online" &&
                ` (backend v${shell.health.version}, schema v${shell.health.database.schema_version ?? "?"})`}
            </p>
          </div>

          <div className="flex items-center gap-3">
            {shell.kind === "online" && (
              <>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-mono font-medium text-emerald-400">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  Backend online
                </span>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  className="inline-flex items-center justify-center min-h-[44px] rounded-lg border border-[#28282e] bg-[#18181c] px-4 py-2 text-sm font-medium text-zinc-300 hover:bg-[#222227] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] transition-colors cursor-pointer"
                >
                  Keluar
                </button>
              </>
            )}
            {shell.kind === "offline" && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs font-mono font-medium text-rose-400">
                <span className="w-1.5 h-1.5 rounded-full bg-rose-400" />
                Backend offline
              </span>
            )}
          </div>
        </div>

        {/* WORKSPACE NAVIGATION TABS */}
        {shell.kind === "online" && (
          <nav
            aria-label="Navigasi utama"
            className="mx-auto flex max-w-7xl gap-1.5 overflow-x-auto px-4 pb-2.5 sm:px-6"
          >
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                aria-current={tab === t.id ? "page" : undefined}
                className={`whitespace-nowrap rounded-lg px-4 py-2.5 min-h-[44px] text-sm font-medium transition-all cursor-pointer flex items-center gap-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] ${
                  tab === t.id
                    ? "bg-amber-500/15 text-amber-300 border border-amber-500/40 shadow-sm"
                    : "text-zinc-400 hover:text-zinc-200 hover:bg-[#18181c]/70"
                }`}
              >
                {t.renderIcon()}
                <span>{t.label}</span>
              </button>
            ))}
          </nav>
        )}
      </header>

      {/* WORKSPACE CONTENT AREA */}
      <div className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {shell.kind === "loading" && (
          <div className="py-20 flex flex-col items-center justify-center gap-3 text-zinc-400">
            <div className="w-6 h-6 border-2 border-amber-500/30 border-t-amber-400 rounded-full animate-spin" />
            <p className="text-base">Memeriksa backend…</p>
          </div>
        )}

        {shell.kind === "auth" && (
          <div className="py-10">
            <LoginPage
              setupRequired={shell.setupRequired}
              onSuccess={() => void refresh()}
            />
          </div>
        )}

        {shell.kind === "offline" && (
          <div className="max-w-xl mx-auto rounded-xl border border-rose-500/30 bg-rose-950/20 p-6 backdrop-blur">
            <p className="font-semibold text-rose-300 text-lg flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-400" />
              <span>Backend offline</span>
            </p>
            <p className="mt-2 text-base text-zinc-300">
              Frontend tidak bisa menghubungi API. Pastikan backend jalan:{" "}
              <code className="rounded bg-[#111113] border border-[#28282e] px-2 py-0.5 text-sm font-mono text-amber-300">
                scripts\start-nexcloud.bat
              </code>{" "}
              dari root proyek.
            </p>
            <p className="mt-2 text-sm font-mono text-zinc-400">{shell.error}</p>
            <button
              type="button"
              onClick={() => void refresh()}
              className="mt-4 inline-flex items-center justify-center min-h-[44px] rounded-lg bg-amber-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-amber-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] transition-colors cursor-pointer"
            >
              Coba lagi
            </button>
          </div>
        )}

        {shell.kind === "online" && (
          <div className="space-y-6">
            {tab === "dashboard" && <Dashboard onNavigate={(t) => setTab(t as Tab)} />}
            {tab === "files" && <FileBrowser />}
            {tab === "search" && <SearchPanel />}
            {tab === "providers" && <ProvidersPanel />}
            {tab === "transfers" && <TransfersPanel />}
            {tab === "settings" && <SettingsPanel />}
          </div>
        )}

        <footer className="mt-12 pt-6 border-t border-[#28282e]/60 text-center text-sm leading-relaxed text-zinc-400">
          <p>
            Semua angka dan status di halaman ini berasal dari API backend live (tidak ada data palsu).
            Kapasitas yang tidak diketahui ditampilkan sebagai "tidak diketahui", bukan sebagai ruang kosong tak terbatas.
            File tidak pernah diklaim terenkripsi oleh NexCloud (enkripsi ditunda, keputusan owner 6 Nov 2026).
          </p>
        </footer>
      </div>
    </main>
  );
}
