import { useCallback, useEffect, useRef, useState } from "react";

const API = "https://nexcloud-cloud.akmaludienramadhan1.workers.dev";

interface CloudFile {
  id: string;
  name: string;
  size: number;
  created_at: string;
}

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("nexcloud_token") ?? "");
  const [password, setPassword] = useState("");
  const [files, setFiles] = useState<CloudFile[]>([]);
  const [quota, setQuota] = useState<{ used: number; total: number } | null>(null);
  const [log, setLog] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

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
    const p = await api("/providers");
    setQuota({ used: p.providers[0].used_bytes, total: p.providers[0].quota_bytes });
    const f = await api("/files");
    setFiles(f.files);
  }, [api]);

  useEffect(() => {
    if (token) refresh().catch((e) => say(`Error: ${e.message}`));
  }, [token, refresh, say]);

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

  async function uploadOne(file: File) {
    say(`Upload ${file.name} (${fmtSize(file.size)})...`);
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
      say(`Upload selesai: ${file.name}`);
    } catch (e) {
      await api(`/uploads/${up.upload_id}`, { method: "DELETE" }).catch(() => {});
      throw e;
    }
  }

  async function uploadFiles(list: FileList | File[]) {
    setBusy(true);
    try {
      for (const file of [...list]) await uploadOne(file);
      await refresh();
    } catch (e) {
      say(`Error upload: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  async function download(file: CloudFile) {
    const d = await api(`/files/${file.id}/download`);
    window.open(d.url, "_blank");
  }

  async function trash(file: CloudFile) {
    await api(`/files/${file.id}`, { method: "DELETE" });
    say(`${file.name} dipindah ke trash.`);
    await refresh();
  }

  if (!token) {
    return (
      <main className="login">
        <h1>NexCloud</h1>
        <p>Cloud pribadi. File tersimpan di Backblaze B2 privat, kuota aman 9,5 GB, tanpa kartu.</p>
        <input
          type="password"
          placeholder="Password admin"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && login()}
        />
        <button onClick={login} disabled={busy || !password}>
          Login perangkat ini
        </button>
        <Log lines={log} />
      </main>
    );
  }

  const pct = quota ? Math.min(100, (quota.used / quota.total) * 100) : 0;
  return (
    <main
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
      className={dragOver ? "drag" : ""}
    >
      <header>
        <h1>NexCloud</h1>
        <button
          onClick={() => {
            localStorage.removeItem("nexcloud_token");
            setToken("");
          }}
        >
          Keluar
        </button>
      </header>

      {quota && (
        <section className="quota">
          <div>
            Terpakai {fmtSize(quota.used)} dari {fmtSize(quota.total)}
          </div>
          <div className="bar">
            <div style={{ width: `${pct}%` }} />
          </div>
        </section>
      )}

      <section className="actions">
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          onChange={(e) => e.target.files && uploadFiles(e.target.files)}
        />
        <button onClick={() => fileInput.current?.click()} disabled={busy}>
          Upload file
        </button>
        <span>atau seret file ke jendela ini</span>
        <button onClick={() => refresh()} disabled={busy}>
          Muat ulang
        </button>
      </section>

      <ul className="files">
        {files.map((f) => (
          <li key={f.id}>
            <span className="name">{f.name}</span>
            <span className="size">{fmtSize(f.size)}</span>
            <button onClick={() => download(f)}>Download</button>
            <button onClick={() => trash(f)}>Trash</button>
          </li>
        ))}
        {files.length === 0 && <li className="empty">Belum ada file. Upload yang pertama.</li>}
      </ul>

      <Log lines={log} />
    </main>
  );
}

function Log({ lines }: { lines: string[] }) {
  if (lines.length === 0) return null;
  return <pre className="log">{lines.join("\n")}</pre>;
}
