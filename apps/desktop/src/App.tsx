import { useCallback, useEffect, useMemo, useRef, useState } from "react";

const API = "https://nexcloud-cloud.akmaludienramadhan1.workers.dev";

interface CloudFile {
  id: string;
  name: string;
  size: number;
  created_at: string;
  provider?: string;
}

interface Provider {
  id: string;
  label?: string;
  email?: string;
  quota_bytes: number;
  used_bytes: number;
  connected: boolean;
}

function fmtSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

function kindOf(id: string): "b2" | "drive" | "lain" {
  if (id === "b2") return "b2";
  if (id === "drive" || id.startsWith("drive:")) return "drive";
  return "lain";
}

function providerName(p: Provider): string {
  if (p.label) return p.label;
  const kind = kindOf(p.id);
  if (kind === "b2") return "Rak B2";
  if (kind === "drive") return p.email ? `Rak Drive ${p.email}` : "Rak Drive";
  return `Rak ${p.id}`;
}

function fileOnShelf(file: CloudFile, p: Provider): boolean {
  const fp = file.provider ?? "b2";
  return fp === kindOf(p.id);
}

function thumbClass(name: string): string {
  const ext = name.split(".").pop()?.toLowerCase() ?? "";
  if (["jpg", "jpeg", "png", "gif", "webp", "heic"].includes(ext)) return "t-photo";
  if (["mp4", "mov", "mkv", "webm"].includes(ext)) return "t-video";
  if (["zip", "rar", "7z", "tar", "gz"].includes(ext)) return "t-zip";
  return "t-doc";
}

function Logo({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 220 220"
      role="img"
      aria-label="Logo NexCloud Rak-N"
      className="logo"
    >
      <rect width="220" height="220" rx="30" fill="#2a1d14" />
      <g stroke="#3a2a1e" strokeWidth="3">
        <line x1="44" y1="0" x2="44" y2="220" />
        <line x1="88" y1="0" x2="88" y2="220" />
        <line x1="132" y1="0" x2="132" y2="220" />
        <line x1="176" y1="0" x2="176" y2="220" />
      </g>
      <circle cx="110" cy="104" r="78" fill="#ffbe6e" opacity=".13" />
      <g stroke="#3a2817" strokeWidth="3" strokeLinejoin="round">
        <rect x="34" y="34" width="152" height="15" rx="4" fill="#9a6a3d" />
        <rect x="34" y="171" width="152" height="15" rx="4" fill="#9a6a3d" />
        <rect x="48" y="49" width="22" height="122" fill="#f3dfba" />
        <rect x="150" y="49" width="22" height="122" fill="#f3dfba" />
        <path d="M70 58 L150 162 L150 128 L70 24 Z" fill="#e8956d" transform="translate(0 25)" />
      </g>
      <g fill="none" stroke="#b78f45" strokeWidth="2" opacity=".8">
        <path d="M40 41 q30-4 58 0 t82 0" />
        <path d="M40 178 q30-4 58 0 t82 0" />
        <path d="M54 58 q4 50 0 104 M160 58 q-4 50 0 104" />
      </g>
      <g fill="#3a2817">
        <circle cx="59" cy="62" r="3.5" />
        <circle cx="161" cy="62" r="3.5" />
        <circle cx="59" cy="158" r="3.5" />
        <circle cx="161" cy="158" r="3.5" />
      </g>
      <line x1="168" y1="49" x2="178" y2="76" stroke="#f3dfba" strokeWidth="2.5" />
      <g transform="rotate(9 182 92)">
        <rect x="164" y="76" width="36" height="34" rx="5" fill="#fff6df" stroke="#3a2817" strokeWidth="2.5" />
        <circle cx="182" cy="84" r="3.5" fill="#2a1d14" />
        <text
          x="182"
          y="104"
          textAnchor="middle"
          fontFamily="system-ui, sans-serif"
          fontWeight="900"
          fontSize="13"
          fill="#3a2817"
        >
          01
        </text>
      </g>
    </svg>
  );
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("nexcloud_token") ?? "");
  const [password, setPassword] = useState("");
  const [files, setFiles] = useState<CloudFile[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [view, setView] = useState<"rak" | "trash">("rak");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<"terbaru" | "nama">("terbaru");
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [trashed, setTrashed] = useState<CloudFile[]>([]);
  const [log, setLog] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);

  const say = useCallback((m: string) => setLog((l) => [...l.slice(-30), m]), []);

  const api = useCallback(
    async (path: string, opts: RequestInit = {}) => {
      const res = await fetch(API + path, {
        ...opts,
        headers: {
          "content-type": "application/json",
          authorization: `Bearer ${token}`,
          ...(opts.headers ?? {}),
        },
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
      return data;
    },
    [token],
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [p, f] = await Promise.all([api("/providers"), api("/files")]);
      const list: Provider[] = p.providers ?? [];
      setProviders(list);
      setFiles(f.files ?? []);
      setLoadError("");
      setSelectedId((cur) => {
        if (cur && list.some((x) => x.id === cur)) return cur;
        const first = list.find((x) => x.connected) ?? list[0];
        return first ? first.id : "";
      });
    } catch (e) {
      setLoadError((e as Error).message);
      throw e;
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => {
    if (token) refresh().catch((e) => say(`Error: ${e.message}`));
  }, [token, refresh, say]);

  const selected = providers.find((p) => p.id === selectedId) ?? providers[0] ?? null;

  const shelfFiles = useMemo(() => {
    if (!selected) return [];
    const mine = files.filter((f) => fileOnShelf(f, selected));
    const found = mine.filter((f) => f.name.toLowerCase().includes(query.trim().toLowerCase()));
    return [...found].sort((a, b) =>
      sort === "nama"
        ? a.name.localeCompare(b.name)
        : String(b.created_at).localeCompare(String(a.created_at)),
    );
  }, [files, selected, query, sort]);

  async function login() {
    setBusy(true);
    try {
      const l = await fetch(API + "/auth/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ password }),
      }).then((r) => r.json());
      if (!l.pairing_code) throw new Error(l.error ?? "login gagal");
      const pair = await fetch(API + "/auth/pair", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ code: l.pairing_code, device_name: "NexCloud Desktop", platform: "windows" }),
      }).then((r) => r.json());
      if (!pair.token) throw new Error(pair.error ?? "pairing gagal");
      localStorage.setItem("nexcloud_token", pair.token);
      setToken(pair.token);
      say("Login berhasil, perangkat terdaftar.");
    } catch (e) {
      say(`Error: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  async function uploadOne(file: File, shelf: Provider) {
    say(`Packing ${file.name} (${fmtSize(file.size)}) ke ${providerName(shelf)}...`);
    if (kindOf(shelf.id) === "drive") {
      const up = await api("/uploads", {
        method: "POST",
        body: JSON.stringify({ name: file.name, size: file.size, provider: "drive" }),
      });
      try {
        if (up.mode !== "drive-resumable" || !up.session_url) {
          throw new Error(`Mode upload Drive tidak dikenal: ${up.mode ?? "kosong"}`);
        }
        const put = await fetch(up.session_url, { method: "PUT", body: file });
        if (!put.ok) throw new Error(`PUT ke Drive gagal: HTTP ${put.status}`);
        const done = await put.json().catch(() => ({}));
        if (!done.id) throw new Error("Drive tidak mengembalikan id file.");
        await api(`/uploads/${up.upload_id}/complete`, {
          method: "POST",
          body: JSON.stringify({ drive_file_id: done.id }),
        });
        say(`Packing selesai: ${file.name}`);
      } catch (e) {
        if (up.upload_id) await api(`/uploads/${up.upload_id}`, { method: "DELETE" }).catch(() => {});
        throw e;
      }
      return;
    }
    const up = await api("/uploads", {
      method: "POST",
      body: JSON.stringify({ name: file.name, size: file.size }),
    });
    try {
      if (up.mode === "single") {
        const put = await fetch(up.put_url, { method: "PUT", body: file });
        if (!put.ok) throw new Error(`PUT ke B2 gagal: HTTP ${put.status}`);
        await api(`/uploads/${up.upload_id}/complete`, { method: "POST", body: "{}" });
      } else {
        const parts = [];
        for (let i = 0; i < up.part_count; i++) {
          const chunk = file.slice(i * up.part_size, (i + 1) * up.part_size);
          const p = await api(`/uploads/${up.upload_id}/parts/${i + 1}`, { method: "POST", body: "{}" });
          const put = await fetch(p.put_url, { method: "PUT", body: chunk });
          if (!put.ok) throw new Error(`Bagian ${i + 1} gagal: HTTP ${put.status}`);
          parts.push({ part_number: i + 1, etag: put.headers.get("etag") });
          say(`Bagian ${i + 1}/${up.part_count} selesai.`);
        }
        await api(`/uploads/${up.upload_id}/complete`, {
          method: "POST",
          body: JSON.stringify({ parts }),
        });
      }
      say(`Packing selesai: ${file.name}`);
    } catch (e) {
      await api(`/uploads/${up.upload_id}`, { method: "DELETE" }).catch(() => {});
      throw e;
    }
  }

  async function uploadFiles(list: FileList | File[]) {
    if (!selected) return;
    if (!selected.connected) {
      say(`Packing ditolak: ${providerName(selected)} belum terhubung.`);
      return;
    }
    setBusy(true);
    try {
      for (const file of [...list]) await uploadOne(file, selected);
      await refresh();
    } catch (e) {
      say(`Error packing: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  async function download(file: CloudFile) {
    try {
      const d = await api(`/files/${file.id}/download`);
      window.open(d.url, "_blank");
    } catch (e) {
      say(`Error download: ${(e as Error).message}`);
    }
  }

  async function trash(file: CloudFile) {
    try {
      await api(`/files/${file.id}`, { method: "DELETE" });
      setTrashed((t) => [file, ...t]);
      say(`${file.name} dipindah ke trash.`);
      await refresh();
    } catch (e) {
      say(`Error trash: ${(e as Error).message}`);
    }
  }

  if (!token) {
    return (
      <main className="login-room">
        <section className="login-card">
          <Logo size={84} />
          <h1>NexCloud</h1>
          <p className="tagline">gudang pribadimu</p>
          <p className="login-note">
            Masuk dengan password admin. Perangkat ini didaftarkan sekali, sesudah itu langsung membuka gudang.
          </p>
          <input
            type="password"
            placeholder="Password admin"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && login()}
          />
          <button className="btn-main" onClick={login} disabled={busy || !password}>
            <BtnIcon kind="kunci" />
            <span>{busy ? "Membuka gudang..." : "Login perangkat ini"}</span>
          </button>
          <Log lines={log} />
        </section>
      </main>
    );
  }

  const packDisabled = busy || !selected || !selected.connected;
  const packReason = !selected
    ? "Belum ada rak dari server."
    : !selected.connected
      ? `${providerName(selected)} belum terhubung, packing dinonaktifkan.`
      : "";

  return (
    <main
      className={`room${dragOver ? " drag" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragOver(false);
        uploadFiles(e.dataTransfer.files);
      }}
    >
      <header className="head">
        <Logo size={42} />
        <div className="head-name">
          <strong>NexCloud</strong>
          <small>gudang pribadimu</small>
        </div>
        <span className="sp" />
        <span className="head-dev">
          {providers.filter((p) => p.connected).length} rak terhubung
          <small>{files.length} file di katalog</small>
        </span>
        <button
          className="btn-wood"
          onClick={() => {
            localStorage.removeItem("nexcloud_token");
            setToken("");
          }}
        >
          <BtnIcon kind="keluar" />
          <span>Keluar</span>
        </button>
      </header>

      <div className="body">
        <aside className="shelves" aria-label="Rak provider">
          {providers.length === 0 && !loading && (
            <p className="shelf-note">Server belum mengembalikan rak apa pun.</p>
          )}
          {loading && providers.length === 0 && <p className="shelf-note">Memuat rak...</p>}
          {providers.map((p) => {
            const mine = p.connected ? files.filter((f) => fileOnShelf(f, p)) : [];
            const isSel = selected?.id === p.id && view === "rak";
            return (
              <button
                key={p.id}
                className={`shelf${isSel ? " sel" : ""}${p.connected ? "" : " dim"}`}
                onClick={() => {
                  setSelectedId(p.id);
                  setView("rak");
                  setQuery("");
                }}
                aria-label={`Buka ${providerName(p)}`}
              >
                <span className="slab">
                  <span className="slab-name">{providerName(p).toUpperCase()}</span>
                  <span className={p.connected ? "st ok" : "st off"}>
                    <i className="st-dot" />
                    {p.connected ? "online" : "belum terhubung"}
                  </span>
                  {isSel && <em className="slab-mark">01</em>}
                </span>
                <span className="srow">
                  {mine.slice(0, 3).map((f) =>
                    thumbClass(f.name) === "t-photo" ? (
                      <span key={f.id} className="album">
                        <span className="lab">{f.name.slice(0, 12)}</span>
                      </span>
                    ) : thumbClass(f.name) === "t-doc" ? (
                      <span key={f.id} className="binder">
                        <span className="lab">{f.name.slice(0, 16)}</span>
                      </span>
                    ) : (
                      <span key={f.id} className="box">
                        <span className="lab">{f.name.slice(0, 16)}</span>
                      </span>
                    ),
                  )}
                  {mine.length === 0 && (
                    <span className="box">
                      <span className="lab">{p.connected ? "rak kosong" : "menunggu"}</span>
                    </span>
                  )}
                </span>
                <span className="plank" />
                <span className="shelf-quota">
                  {fmtSize(p.used_bytes)} / {fmtSize(p.quota_bytes)} · {mine.length} file
                </span>
              </button>
            );
          })}
        </aside>

        <section className="win" aria-label="Jendela file">
          <div className="title">
            <span className="dot d-red" />
            <span className="dot d-yellow" />
            <span className="dot d-green" />
            <span>{view === "trash" ? "Trash" : selected ? `${providerName(selected)} dibuka` : "Rak"}</span>
          </div>

          {view === "rak" && (
            <div className="tools">
              <input
                ref={fileInput}
                type="file"
                multiple
                hidden
                onChange={(e) => e.target.files && uploadFiles(e.target.files)}
              />
              <button className="btn-pack" onClick={() => fileInput.current?.click()} disabled={packDisabled}>
                <BtnIcon kind="pack" />
                <span>Packing</span>
              </button>
              <input
                ref={searchInput}
                className="search"
                placeholder="Cari nama file"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Cari nama file"
              />
              <button className="btn-paper" onClick={() => setSort(sort === "terbaru" ? "nama" : "terbaru")}>
                <BtnIcon kind="urut" />
                <span>Urut: {sort}</span>
              </button>
              <button
                className="btn-paper"
                onClick={() => refresh().catch((e) => say(`Error: ${e.message}`))}
                disabled={busy || loading}
              >
                <BtnIcon kind="muat" />
                <span>Muat ulang</span>
              </button>
            </div>
          )}

          <div className="win-body">
            {loading && providers.length === 0 ? (
              <div className="state">
                <span className="state-label">Memuat isi gudang...</span>
              </div>
            ) : loadError && providers.length === 0 ? (
              <div className="state">
                <span className="state-label err">Gagal memuat: {loadError}</span>
                <button className="btn-paper" onClick={() => refresh().catch((e) => say(`Error: ${e.message}`))}>
                  <BtnIcon kind="muat" />
                  <span>Coba lagi</span>
                </button>
              </div>
            ) : view === "trash" ? (
              <div className="state">
                <strong>{trashed.length === 0 ? "Trash sesi ini kosong" : "Baru masuk trash sesi ini"}</strong>
                <p>
                  Daftar trash dari server belum ada di API, jadi yang tampil hanya file yang kamu
                  trash pada sesi ini. Restore juga belum ada, tidak kutampilkan seolah bisa.
                </p>
                {trashed.map((f) => (
                  <p key={f.id} className="trash-item">
                    {f.name} · {fmtSize(f.size)} · {(f.provider ?? "b2").toUpperCase()}
                  </p>
                ))}
              </div>
            ) : !selected ? (
              <div className="state">
                <strong>Belum ada rak</strong>
                <p>Server belum mengembalikan provider apa pun.</p>
              </div>
            ) : !selected.connected ? (
              <div className="state">
                <strong>Rak ini belum terhubung</strong>
                <p>
                  {providerName(selected)} tampil redup karena memang belum aktif. Packing
                  dinonaktifkan sampai rak ini terhubung.
                </p>
              </div>
            ) : shelfFiles.length === 0 ? (
              <div className="state">
                <strong>{query ? "Tidak ketemu" : "Rak ini kosong"}</strong>
                <p>
                  {query
                    ? `Tidak ada file cocok dengan "${query}" di rak ini.`
                    : "Packing file pertama, atau seret file ke jendela ini."}
                </p>
              </div>
            ) : (
              <div className="grid">
                {shelfFiles.map((f) => (
                  <article key={f.id} className="fic">
                    <div className={`thumb ${thumbClass(f.name)}`} />
                    <div className="fname" title={f.name}>
                      {f.name}
                    </div>
                    <div className="fmeta">{fmtSize(f.size)}</div>
                    <span className="prov">{(f.provider ?? "b2").toUpperCase()}</span>
                    <div className="factions">
                      <button className="cap cap-dl" onClick={() => download(f)}>
                        <BtnIcon kind="download" />
                        <span>Download</span>
                      </button>
                      <button className="cap cap-tr" onClick={() => trash(f)}>
                        <BtnIcon kind="trash" />
                        <span>Trash</span>
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>

          <div className="status">
            <span>{packReason || (busy ? "Packing berjalan..." : "Seret file ke jendela ini untuk packing")}</span>
            <span className="tabular">
              {selected
                ? `${fmtSize(selected.used_bytes)} / ${fmtSize(selected.quota_bytes)}`
                : "-"}
            </span>
          </div>
        </section>
      </div>

      {dragOver && <div className="drag-note">Lepas untuk packing ke {selected ? providerName(selected) : "rak"}</div>}
      <Log lines={log} />

      <nav className="dock" aria-label="Dock">
        <button className={view === "rak" ? "on" : ""} onClick={() => setView("rak")}>
          <DockIcon kind="rak" />
          <span>RAK</span>
          {view === "rak" && <em>01</em>}
        </button>
        <button onClick={() => fileInput.current?.click()} disabled={packDisabled} title={packReason}>
          <DockIcon kind="pack" />
          <span>PACK</span>
        </button>
        <button
          onClick={() => {
            setView("rak");
            requestAnimationFrame(() => searchInput.current?.focus());
          }}
        >
          <DockIcon kind="cari" />
          <span>CARI</span>
        </button>
        <button className={view === "trash" ? "on" : ""} onClick={() => setView("trash")}>
          <DockIcon kind="trash" />
          <span>TRASH</span>
          {view === "trash" && <em>01</em>}
        </button>
      </nav>
    </main>
  );
}

function BtnIcon({ kind }: { kind: "kunci" | "keluar" | "pack" | "urut" | "muat" | "download" | "trash" }) {
  const paths = {
    kunci: "M15 9l6-6M12 12l3-3M18 3h3v3",
    keluar: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3",
    pack: "M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8",
    urut: "M7 4v13M4 14l3 3 3-3M17 20V7M14 10l3-3 3 3",
    muat: "M20 12a8 8 0 1 1-2.3-5.6M20 3v5h-5",
    download: "M12 3v12M6 10l6 6 6-6M4 21h16",
    trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  };
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
      {kind === "kunci" && <circle cx="8" cy="16" r="5" />}
      <path d={paths[kind]} />
    </svg>
  );
}

function DockIcon({ kind }: { kind: "rak" | "pack" | "cari" | "trash" }) {
  const paths = {
    rak: "M4 4v16M20 4v16M4 8h16M4 16h16M8 8v8M12 8v8",
    pack: "M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8",
    cari: "M15.5 15.5L21 21",
    trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  };
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={kind === "cari" ? 2.4 : 2} aria-hidden="true">
      {kind === "cari" && <circle cx="10.5" cy="10.5" r="6.5" />}
      <path d={paths[kind]} />
    </svg>
  );
}

function Log({ lines }: { lines: string[] }) {
  if (lines.length === 0) return null;
  return <pre className="log">{lines.join("\n")}</pre>;
}
