// NexCloud cloud API (Fase A): Cloudflare Worker + D1 + Backblaze B2.
// The Worker never proxies file bytes. It authenticates devices, keeps the
// catalog, enforces the Rp0 quota, and signs short-lived B2 URLs.

import { hashPassword, newDeviceToken, newId, newPairingCode, sha256Hex, verifyPassword } from "./auth.ts";
import { objectUrl, presignUrl, signedHeaders, type S3Config } from "./sigv4.ts";
import { driveAbout, driveConnected, driveDownload, driveResumableSession, getGoogleAccount, getSetting, listGoogleAccounts, pickDriveAccount, setSetting } from "./drive.ts";

export interface Env {
  DB: D1Database;
  ADMIN_PASSWORD_HASH: string; // secret, pbkdf2-sha256$... (see scripts/hash-password.mjs)
  B2_ENDPOINT: string; // e.g. https://s3.us-west-004.backblazeb2.com
  B2_REGION: string;
  B2_BUCKET: string;
  B2_KEY_ID: string; // secret
  B2_APP_KEY: string; // secret
  QUOTA_BYTES?: string; // default 9.5 GiB, hard stop below B2's 10 GB free tier
  GOOGLE_CLIENT_ID?: string; // secret, Fase E
  GOOGLE_CLIENT_SECRET?: string; // secret, Fase E
}

const DEFAULT_QUOTA = Math.floor(9.5 * 1024 * 1024 * 1024);
const PART_SIZE = 8 * 1024 * 1024;
const PRESIGN_TTL = 15 * 60;

const CORS_HEADERS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, DELETE, OPTIONS",
  "access-control-allow-headers": "authorization, content-type",
};

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json", ...CORS_HEADERS },
  });
}

function s3(env: Env): S3Config {
  return {
    endpoint: env.B2_ENDPOINT,
    region: env.B2_REGION,
    bucket: env.B2_BUCKET,
    accessKeyId: env.B2_KEY_ID,
    secretAccessKey: env.B2_APP_KEY,
  };
}

function quotaBytes(env: Env): number {
  const q = Number(env.QUOTA_BYTES);
  return Number.isFinite(q) && q > 0 ? q : DEFAULT_QUOTA;
}

async function audit(env: Env, action: string, detail = ""): Promise<void> {
  await env.DB.prepare("INSERT INTO audit_logs (id, action, detail, created_at) VALUES (?, ?, ?, ?)")
    .bind(newId(), action, detail, new Date().toISOString())
    .run();
}

async function requireDevice(env: Env, req: Request): Promise<{ id: string } | null> {
  const auth = req.headers.get("authorization") ?? "";
  if (!auth.startsWith("Bearer ")) return null;
  const tokenHash = await sha256Hex(auth.slice(7));
  const row = await env.DB.prepare(
    "SELECT id FROM devices WHERE token_hash = ? AND revoked_at IS NULL",
  )
    .bind(tokenHash)
    .first<{ id: string }>();
  if (!row) return null;
  await env.DB.prepare("UPDATE devices SET last_seen_at = ? WHERE id = ?")
    .bind(new Date().toISOString(), row.id)
    .run();
  return row;
}

async function usedBytes(env: Env): Promise<number> {
  // Pending uploads older than a day are abandoned attempts, not usage.
  const cutoff = new Date(Date.now() - 24 * 3600_000).toISOString();
  const row = await env.DB.prepare(
    "SELECT COALESCE(SUM(size), 0) AS total FROM files WHERE status = 'active' OR (status = 'pending' AND created_at > ?)",
  )
    .bind(cutoff)
    .first<{ total: number }>();
  return row?.total ?? 0;
}

export function quotaAllows(used: number, incoming: number, quota: number): boolean {
  return incoming >= 0 && used + incoming <= quota;
}

async function b2Call(
  env: Env,
  method: string,
  key: string,
  query: Record<string, string>,
  body = "",
): Promise<Response> {
  const cfg = s3(env);
  const headers = await signedHeaders(cfg, method, key, query, body);
  return fetch(objectUrl(cfg, key, query), { method, headers, body: body || undefined });
}

function xmlEscape(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    const path = url.pathname;
    const method = req.method;

    try {
      // Desktop (Tauri) and other cross-origin clients send a preflight.
      // Auth is a bearer token, never cookies, so a wildcard origin is safe.
      if (method === "OPTIONS") {
        return new Response(null, { status: 204, headers: CORS_HEADERS });
      }

      if (path === "/health" && method === "GET") {
        return json({ ok: true, service: "nexcloud-cloud", version: "0.1.0" });
      }

      // One-time setup helper: computes the ADMIN_PASSWORD_HASH in the
      // owner's browser. The password never leaves the device.
      if (path === "/setup" && method === "GET") {
        return new Response(SETUP_PAGE, { headers: { "content-type": "text/html; charset=utf-8" } });
      }

      if (path === "/app" && method === "GET") {
        return new Response(APP_PAGE, { headers: { "content-type": "text/html; charset=utf-8" } });
      }

      // --- Auth: password -> short-lived pairing code -> device token ---
      if (path === "/auth/login" && method === "POST") {
        const { password } = (await req.json()) as { password?: string };
        if (!password || !(await verifyPassword(password, env.ADMIN_PASSWORD_HASH))) {
          await audit(env, "login_failed");
          return json({ error: "password salah" }, 401);
        }
        const code = newPairingCode();
        const now = new Date();
        await env.DB.prepare(
          "INSERT INTO pairings (id, code_hash, created_at, expires_at) VALUES (?, ?, ?, ?)",
        )
          .bind(newId(), await sha256Hex(code), now.toISOString(), new Date(now.getTime() + 10 * 60_000).toISOString())
          .run();
        await audit(env, "pairing_created");
        return json({ pairing_code: code, expires_in_seconds: 600 });
      }

      if (path === "/auth/pair" && method === "POST") {
        const { code, device_name, platform } = (await req.json()) as {
          code?: string; device_name?: string; platform?: string;
        };
        if (!code || !device_name || !platform) return json({ error: "code, device_name, platform wajib" }, 400);
        const row = await env.DB.prepare(
          "SELECT id FROM pairings WHERE code_hash = ? AND used_at IS NULL AND expires_at > ?",
        )
          .bind(await sha256Hex(code), new Date().toISOString())
          .first<{ id: string }>();
        if (!row) return json({ error: "kode pairing tidak valid atau kedaluwarsa" }, 401);
        await env.DB.prepare("UPDATE pairings SET used_at = ? WHERE id = ?")
          .bind(new Date().toISOString(), row.id)
          .run();
        const token = newDeviceToken();
        const deviceId = newId();
        await env.DB.prepare(
          "INSERT INTO devices (id, name, platform, token_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        )
          .bind(deviceId, device_name, platform, await sha256Hex(token), new Date().toISOString())
          .run();
        await audit(env, "device_paired", `${platform}:${device_name}`);
        return json({ device_id: deviceId, token });
      }

      // --- Google Drive OAuth callback (Fase E) ---
      if (path === "/oauth/google/callback" && method === "GET") {
        const code = url.searchParams.get("code");
        const state = url.searchParams.get("state");
        const savedState = await getSetting(env, "google_oauth_state");
        if (!code || !state || state !== savedState) {
          return new Response("State OAuth tidak valid. Ulangi dari aplikasi.", { status: 400 });
        }
        const tokenRes = await fetch("https://oauth2.googleapis.com/token", {
          method: "POST",
          headers: { "content-type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({
            client_id: env.GOOGLE_CLIENT_ID ?? "",
            client_secret: env.GOOGLE_CLIENT_SECRET ?? "",
            code,
            grant_type: "authorization_code",
            redirect_uri: `${url.origin}/oauth/google/callback`,
          }),
        });
        const tokens = (await tokenRes.json().catch(() => ({}))) as {
          refresh_token?: string; error?: string;
        };
        if (!tokenRes.ok || !tokens.refresh_token) {
          return new Response(`OAuth gagal: ${tokens.error ?? tokenRes.status}. Pastikan akses offline diizinkan.`, { status: 502 });
        }
        const probe = {
          id: "", label: "", email: "", refresh_token: tokens.refresh_token,
          folder_id: null, created_at: "",
        };
        const about = await driveAbout(env, probe);
        if (!about?.email) {
          return new Response("OAuth berhasil tapi email akun tidak terbaca. Coba lagi.", { status: 502 });
        }
        const existing = await env.DB.prepare(
          "SELECT id FROM google_accounts WHERE email = ?",
        ).bind(about.email).first<{ id: string }>();
        if (existing) {
          await env.DB.prepare("UPDATE google_accounts SET refresh_token = ? WHERE id = ?")
            .bind(tokens.refresh_token, existing.id).run();
        } else {
          const count = await env.DB.prepare("SELECT COUNT(*) AS n FROM google_accounts")
            .first<{ n: number }>();
          const label = `Drive ${String.fromCharCode(65 + (count?.n ?? 0))}`;
          await env.DB.prepare(
            "INSERT INTO google_accounts (id, label, email, refresh_token, created_at) VALUES (?, ?, ?, ?, ?)",
          ).bind(newId(), label, about.email, tokens.refresh_token, new Date().toISOString()).run();
        }
        await audit(env, "google_drive_connected", about.email);
        return new Response(`<h1>Google Drive terhubung ke NexCloud.</h1><p>Akun: ${about.email}. Tutup tab ini, kembali ke aplikasi. Hubungkan lagi untuk menambah akun lain.</p>`, {
          headers: { "content-type": "text/html; charset=utf-8" },
        });
      }

      // Drive download stream with a short-lived ticket (no device token
      // in the browser address bar).
      if (path === "/drive-download" && method === "GET") {
        const ticket = url.searchParams.get("ticket") ?? "";
        const row = await env.DB.prepare(
          "SELECT value FROM settings WHERE key = ?",
        ).bind(`ticket:${await sha256Hex(ticket)}`).first<{ value: string }>();
        if (!row) return json({ error: "tiket tidak valid" }, 401);
        const [accountId, driveFileId, expires] = row.value.split("|");
        if (Date.now() > Number(expires)) return json({ error: "tiket kedaluwarsa" }, 401);
        const account = await getGoogleAccount(env, accountId);
        if (!account) return json({ error: "akun Drive tidak ditemukan" }, 404);
        const upstream = await driveDownload(env, account, driveFileId);
        return new Response(upstream.body, {
          status: upstream.status,
          headers: {
            "content-type": upstream.headers.get("content-type") ?? "application/octet-stream",
            "content-disposition": "attachment",
          },
        });
      }

      // Everything below needs a device token.
      const device = await requireDevice(env, req);
      if (!device) return json({ error: "token perangkat tidak valid" }, 401);

      if (path === "/devices" && method === "GET") {
        const rows = await env.DB.prepare(
          "SELECT id, name, platform, created_at, last_seen_at, revoked_at FROM devices ORDER BY created_at",
        ).all();
        return json({ devices: rows.results });
      }

      const revokeMatch = path.match(/^\/devices\/([^/]+)$/);
      if (revokeMatch && method === "DELETE") {
        await env.DB.prepare("UPDATE devices SET revoked_at = ? WHERE id = ?")
          .bind(new Date().toISOString(), revokeMatch[1])
          .run();
        await audit(env, "device_revoked", revokeMatch[1]);
        return json({ ok: true });
      }

      // One-time: allow browser uploads from this Worker's own origin.
      // B2 bucket CORS is set through the native API, not the S3 API.
      if (path === "/admin/cors" && method === "POST") {
        const origin = new URL(req.url).origin;
        const basic = btoa(`${env.B2_KEY_ID}:${env.B2_APP_KEY}`);
        const authRes = await fetch("https://api.backblazeb2.com/b2api/v3/b2_authorize_account", {
          headers: { authorization: `Basic ${basic}` },
        });
        const auth = (await authRes.json().catch(() => ({}))) as {
          accountId?: string;
          authorizationToken?: string;
          apiInfo?: { storageApi?: { apiUrl?: string } };
          message?: string;
        };
        const apiUrl = auth.apiInfo?.storageApi?.apiUrl;
        if (!authRes.ok || !apiUrl || !auth.accountId) {
          return json({ error: "otorisasi B2 gagal", detail: auth.message ?? authRes.status }, 502);
        }
        const token = auth.authorizationToken ?? "";
        const listRes = await fetch(`${apiUrl}/b2api/v3/b2_list_buckets`, {
          method: "POST",
          headers: { authorization: token, "content-type": "application/json" },
          body: JSON.stringify({ accountId: auth.accountId, bucketName: env.B2_BUCKET }),
        });
        const list = (await listRes.json().catch(() => ({}))) as {
          buckets?: { bucketId: string }[];
          message?: string;
        };
        const bucketId = list.buckets?.[0]?.bucketId;
        if (!listRes.ok || !bucketId) {
          return json({ error: "bucket tidak ditemukan via API B2", detail: list.message ?? listRes.status }, 502);
        }
        const updRes = await fetch(`${apiUrl}/b2api/v3/b2_update_bucket`, {
          method: "POST",
          headers: { authorization: token, "content-type": "application/json" },
          body: JSON.stringify({
            accountId: auth.accountId,
            bucketId,
            corsRules: [
              {
                corsRuleName: "nexcloud-web",
                allowedOrigins: [origin],
                allowedOperations: ["s3_put", "s3_get"],
                allowedHeaders: ["*"],
                exposeHeaders: ["etag"],
                maxAgeSeconds: 3600,
              },
            ],
          }),
        });
        const upd = (await updRes.json().catch(() => ({}))) as { message?: string };
        if (!updRes.ok) {
          return json({ error: "B2 menolak konfigurasi CORS", detail: upd.message ?? updRes.status }, 502);
        }
        await audit(env, "cors_configured", origin);
        return json({ ok: true, origin });
      }

      // Server-side round trip to B2 with a presigned URL: isolates
      // signature/key problems from browser CORS problems.
      if (path === "/admin/selftest" && method === "POST") {
        const key = `selftest/${newId()}.txt`;
        const body = "nexcloud-selftest";
        let putUrl = await presignUrl(s3(env), "PUT", key, 300);
        let put = await fetch(putUrl, { method: "PUT", body });
        if (!put.ok) {
          const firstDetail = (await put.text()).slice(0, 300);
          // Some S3 clones reject %2F inside X-Amz-Credential; retry raw.
          putUrl = putUrl.replace(/X-Amz-Credential=([^&]+)/, (m, v) => "X-Amz-Credential=" + decodeURIComponent(v));
          put = await fetch(putUrl, { method: "PUT", body });
          if (!put.ok) {
            return json({ error: "PUT presigned ke B2 gagal", status: put.status, detail: firstDetail + " || retry: " + (await put.text()).slice(0, 300) + " || key_id_len=" + env.B2_KEY_ID.length }, 502);
          }
        }
        const getUrl = await presignUrl(s3(env), "GET", key, 300);
        const get = await fetch(getUrl);
        const text = await get.text();
        await b2Call(env, "DELETE", key, {});
        if (!get.ok || text !== body) {
          return json({ error: "GET presigned dari B2 gagal", status: get.status, detail: text.slice(0, 400) }, 502);
        }
        await audit(env, "selftest_ok", key);
        return json({ ok: true });
      }

      if (path === "/providers" && method === "GET") {
        const used = await usedBytes(env);
        const providers: unknown[] = [
          { id: "b2", quota_bytes: quotaBytes(env), used_bytes: used, connected: true },
        ];
        const accounts = await listGoogleAccounts(env);
        if (!accounts.length) {
          providers.push({ id: "drive", quota_bytes: 0, used_bytes: 0, connected: false });
        }
        for (const account of accounts) {
          const q = await driveAbout(env, account);
          providers.push({
            id: `drive:${account.id}`,
            label: account.label,
            email: account.email,
            quota_bytes: q?.total ?? 15 * 1024 * 1024 * 1024,
            used_bytes: q?.used ?? 0,
            connected: Boolean(q),
          });
        }
        return json({ providers });
      }

      if (path === "/oauth/google/start" && method === "POST") {
        if (!env.GOOGLE_CLIENT_ID) {
          return json({ error: "GOOGLE_CLIENT_ID belum dipasang di Worker" }, 503);
        }
        const state = newDeviceToken();
        await setSetting(env, "google_oauth_state", state);
        const params = new URLSearchParams({
          client_id: env.GOOGLE_CLIENT_ID,
          redirect_uri: `${url.origin}/oauth/google/callback`,
          response_type: "code",
          scope: "https://www.googleapis.com/auth/drive.file",
          access_type: "offline",
          prompt: "consent",
          state,
        });
        return json({ url: `https://accounts.google.com/o/oauth2/v2/auth?${params}` });
      }

      if (path === "/files" && method === "GET") {
        const folder = url.searchParams.get("folder") ?? "/";
        const rows = await env.DB.prepare(
          "SELECT id, name, folder, size, hash, provider, status, created_at, updated_at FROM files WHERE folder = ? AND status = 'active' ORDER BY name",
        )
          .bind(folder)
          .all();
        return json({ files: rows.results });
      }

      const fileMatch = path.match(/^\/files\/([^/]+)$/);
      if (fileMatch && method === "DELETE") {
        await env.DB.prepare("UPDATE files SET status = 'trash', updated_at = ? WHERE id = ?")
          .bind(new Date().toISOString(), fileMatch[1])
          .run();
        await audit(env, "file_trashed", fileMatch[1]);
        return json({ ok: true });
      }

      const downloadMatch = path.match(/^\/files\/([^/]+)\/download$/);
      if (downloadMatch && method === "GET") {
        const file = await env.DB.prepare(
          "SELECT object_key, name, provider, provider_account FROM files WHERE id = ? AND status = 'active'",
        )
          .bind(downloadMatch[1])
          .first<{ object_key: string; name: string; provider: string; provider_account: string | null }>();
        if (!file) return json({ error: "file tidak ditemukan" }, 404);
        if (file.provider === "drive") {
          const ticket = newDeviceToken();
          await setSetting(
            env,
            `ticket:${await sha256Hex(ticket)}`,
            `${file.provider_account ?? ""}|${file.object_key}|${Date.now() + PRESIGN_TTL * 1000}`,
          );
          return json({
            url: `${url.origin}/drive-download?ticket=${ticket}`,
            name: file.name,
            expires_in_seconds: PRESIGN_TTL,
          });
        }
        const downloadUrl = await presignUrl(s3(env), "GET", file.object_key, PRESIGN_TTL);
        return json({ url: downloadUrl, name: file.name, expires_in_seconds: PRESIGN_TTL });
      }

      // --- Uploads: quota gate first, then presigned direct-to-B2 ---
      if (path === "/uploads" && method === "POST") {
        const { name, size, hash, folder, provider } = (await req.json()) as {
          name?: string; size?: number; hash?: string; folder?: string; provider?: string;
        };
        if (!name || typeof size !== "number" || size < 0) {
          return json({ error: "name dan size wajib" }, 400);
        }
        const used = await usedBytes(env);
        let target = provider === "drive" ? "drive" : "b2";
        if (target === "b2" && !quotaAllows(used, size, quotaBytes(env))) {
          if (await driveConnected(env)) {
            target = "drive";
          } else {
            return json(
              { error: "kuota B2 penuh dan Drive belum terhubung", used_bytes: used, quota_bytes: quotaBytes(env) },
              413,
            );
          }
        }
        if (target === "drive") {
          const account = await pickDriveAccount(env, size);
          if (!account) {
            return json({ error: "tidak ada akun Drive terhubung yang muat file ini" }, 503);
          }
          const fileId = newId();
          const now = new Date().toISOString();
          await env.DB.prepare(
            "INSERT INTO files (id, name, folder, size, hash, provider, provider_account, object_key, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'drive', ?, ?, 'pending', ?, ?)",
          )
            .bind(fileId, name, folder ?? "/", size, hash ?? null, account.id, `drive-pending/${fileId}`, now, now)
            .run();
          const uploadId = newId();
          await env.DB.prepare(
            "INSERT INTO uploads (id, file_id, multipart_id, part_size, created_at, expires_at) VALUES (?, ?, NULL, ?, ?, ?)",
          )
            .bind(uploadId, fileId, PART_SIZE, now, new Date(Date.now() + 24 * 3600_000).toISOString())
            .run();
          const sessionUrl = await driveResumableSession(env, account, name, size);
          return json({
            upload_id: uploadId,
            file_id: fileId,
            mode: "drive-resumable",
            provider: "drive",
            account_label: account.label,
            session_url: sessionUrl,
            part_size: PART_SIZE,
          });
        }
        const fileId = newId();
        const objectKey = `files/${fileId}/${name}`;
        const now = new Date().toISOString();
        await env.DB.prepare(
          "INSERT INTO files (id, name, folder, size, hash, provider, object_key, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'b2', ?, 'pending', ?, ?)",
        )
          .bind(fileId, name, folder ?? "/", size, hash ?? null, objectKey, now, now)
          .run();

        const uploadId = newId();
        const expires = new Date(Date.now() + 24 * 3600_000).toISOString();
        if (size <= PART_SIZE) {
          await env.DB.prepare(
            "INSERT INTO uploads (id, file_id, multipart_id, part_size, created_at, expires_at) VALUES (?, ?, NULL, ?, ?, ?)",
          )
            .bind(uploadId, fileId, PART_SIZE, now, expires)
            .run();
          const putUrl = await presignUrl(s3(env), "PUT", objectKey, PRESIGN_TTL);
          return json({ upload_id: uploadId, file_id: fileId, mode: "single", put_url: putUrl });
        }

        const init = await b2Call(env, "POST", objectKey, { uploads: "" });
        const initText = await init.text();
        const multipartId = initText.match(/<UploadId>([^<]+)<\/UploadId>/)?.[1];
        if (!init.ok || !multipartId) {
          await env.DB.prepare("DELETE FROM files WHERE id = ?").bind(fileId).run();
          return json({ error: "gagal memulai multipart upload di B2" }, 502);
        }
        await env.DB.prepare(
          "INSERT INTO uploads (id, file_id, multipart_id, part_size, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
        )
          .bind(uploadId, fileId, multipartId, PART_SIZE, now, expires)
          .run();
        return json({
          upload_id: uploadId,
          file_id: fileId,
          mode: "multipart",
          part_size: PART_SIZE,
          part_count: Math.ceil(size / PART_SIZE),
        });
      }

      const partMatch = path.match(/^\/uploads\/([^/]+)\/parts\/(\d+)$/);
      if (partMatch && method === "POST") {
        const upload = await env.DB.prepare(
          "SELECT u.multipart_id, f.object_key FROM uploads u JOIN files f ON f.id = u.file_id WHERE u.id = ?",
        )
          .bind(partMatch[1])
          .first<{ multipart_id: string | null; object_key: string }>();
        if (!upload?.multipart_id) return json({ error: "upload multipart tidak ditemukan" }, 404);
        const partUrl = await presignUrl(s3(env), "PUT", upload.object_key, PRESIGN_TTL, {
          partNumber: partMatch[2],
          uploadId: upload.multipart_id,
        });
        return json({ put_url: partUrl, expires_in_seconds: PRESIGN_TTL });
      }

      const completeMatch = path.match(/^\/uploads\/([^/]+)\/complete$/);
      if (completeMatch && method === "POST") {
        const { parts, drive_file_id } = (await req.json().catch(() => ({}))) as {
          parts?: { part_number: number; etag: string }[];
          drive_file_id?: string;
        };
        const upload = await env.DB.prepare(
          "SELECT u.file_id, u.multipart_id, f.object_key FROM uploads u JOIN files f ON f.id = u.file_id WHERE u.id = ?",
        )
          .bind(completeMatch[1])
          .first<{ file_id: string; multipart_id: string | null; object_key: string }>();
        if (!upload) return json({ error: "upload tidak ditemukan" }, 404);

        if (upload.multipart_id) {
          if (!parts?.length) return json({ error: "parts wajib untuk multipart" }, 400);
          const xml =
            "<CompleteMultipartUpload>" +
            parts
              .sort((a, b) => a.part_number - b.part_number)
              .map((p) => `<Part><PartNumber>${p.part_number}</PartNumber><ETag>${xmlEscape(p.etag)}</ETag></Part>`)
              .join("") +
            "</CompleteMultipartUpload>";
          const done = await b2Call(env, "POST", upload.object_key, { uploadId: upload.multipart_id }, xml);
          const doneText = await done.text();
          if (!done.ok || doneText.includes("<Error>")) {
            return json({ error: "B2 menolak penyelesaian multipart" }, 502);
          }
        }
        const now = new Date().toISOString();
        if (drive_file_id) {
          await env.DB.prepare(
            "UPDATE files SET status = 'active', object_key = ?, updated_at = ? WHERE id = ?",
          )
            .bind(drive_file_id, now, upload.file_id)
            .run();
        } else {
          await env.DB.prepare("UPDATE files SET status = 'active', updated_at = ? WHERE id = ?")
            .bind(now, upload.file_id)
            .run();
        }
        await env.DB.prepare("DELETE FROM uploads WHERE id = ?").bind(completeMatch[1]).run();
        await audit(env, "upload_completed", upload.file_id);
        return json({ ok: true, file_id: upload.file_id });
      }

      const abortMatch = path.match(/^\/uploads\/([^/]+)$/);
      if (abortMatch && method === "DELETE") {
        const upload = await env.DB.prepare(
          "SELECT u.file_id, u.multipart_id, f.object_key FROM uploads u JOIN files f ON f.id = u.file_id WHERE u.id = ?",
        )
          .bind(abortMatch[1])
          .first<{ file_id: string; multipart_id: string | null; object_key: string }>();
        if (!upload) return json({ error: "upload tidak ditemukan" }, 404);
        if (upload.multipart_id) {
          await b2Call(env, "DELETE", upload.object_key, { uploadId: upload.multipart_id });
        }
        await env.DB.prepare("DELETE FROM uploads WHERE id = ?").bind(abortMatch[1]).run();
        await env.DB.prepare("DELETE FROM files WHERE id = ? AND status = 'pending'")
          .bind(upload.file_id)
          .run();
        return json({ ok: true });
      }

      return json({ error: "route tidak ditemukan" }, 404);
    } catch (err) {
      return json({ error: "kesalahan server", detail: String(err) }, 500);
    }
  },
};

// Re-exported for the password-hash helper script and tests.
export { hashPassword };

const SETUP_PAGE = `<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NexCloud Setup</title>
<style>body{font-family:system-ui;margin:2rem auto;max-width:34rem;padding:0 1rem}
input,button,textarea{width:100%;padding:.7rem;margin:.4rem 0;font-size:1rem;box-sizing:border-box}
textarea{height:6rem}</style></head><body>
<h1>NexCloud Setup</h1>
<p>Buat hash password admin. Password dihitung di perangkat ini saja dan
tidak dikirim ke mana pun. Salin hasilnya ke secret
<b>ADMIN_PASSWORD_HASH</b> di dashboard Cloudflare.</p>
<input id="pw" type="password" placeholder="Password admin baru (min. 12 karakter)" autocomplete="new-password">
<button id="go">Buat hash</button>
<textarea id="out" readonly placeholder="Hasil hash muncul di sini"></textarea>
<script>
const b64 = (bytes) => btoa(String.fromCharCode(...bytes));
document.getElementById("go").onclick = async () => {
  const pw = document.getElementById("pw").value;
  if (pw.length < 12) { alert("Password minimal 12 karakter"); return; }
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt, iterations: 100000 }, key, 256);
  document.getElementById("out").value =
    "pbkdf2-sha256$100000$" + b64(salt) + "$" + b64(new Uint8Array(bits));
};
</script></body></html>`;

const APP_PAGE = `<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NexCloud</title>
<style>body{font-family:system-ui;margin:2rem auto;max-width:40rem;padding:0 1rem}
input,button{padding:.6rem;margin:.3rem 0;font-size:1rem}
#log{white-space:pre-wrap;background:#111;color:#eee;padding:1rem;border-radius:.5rem;min-height:6rem}
li{margin:.4rem 0}</style></head><body>
<h1>NexCloud</h1>
<div id="loginBox">
<input id="pw" type="password" placeholder="Password admin" autocomplete="current-password">
<button id="login">Login perangkat ini</button>
</div>
<div id="mainBox" hidden>
<p id="quota"></p>
<input id="file" type="file">
<button id="upload">Upload</button>
<button id="cors">Aktifkan CORS bucket (sekali)</button>
<button id="selftest">Tes server ke B2</button>
<button id="drive">Hubungkan Google Drive</button>
<ul id="files"></ul>
</div>
<div id="log"></div>
<script>
const log = (m) => { document.getElementById("log").textContent += m + "\\n"; };
let token = localStorage.getItem("nexcloud_token") || "";
const api = async (path, opts = {}) => {
  const res = await fetch(path, { ...opts, headers: { "content-type": "application/json", authorization: "Bearer " + token, ...(opts.headers || {}) } });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error((data.error || ("HTTP " + res.status)) + (data.detail ? " | " + data.detail : "") + (data.status ? " | status " + data.status : ""));
  return data;
};
async function refresh() {
  const p = await api("/providers");
  const b2 = p.providers[0];
  document.getElementById("quota").textContent =
    "Terpakai " + (b2.used_bytes / 1048576).toFixed(1) + " MB dari " + (b2.quota_bytes / 1073741824).toFixed(1) + " GB";
  const f = await api("/files");
  document.getElementById("files").innerHTML = f.files.map((x) =>
    "<li>" + x.name + " (" + (x.size / 1024).toFixed(1) + " KB) " +
    '<button data-dl="' + x.id + '">Download</button></li>').join("");
  document.querySelectorAll("[data-dl]").forEach((b) => b.onclick = async () => {
    const d = await api("/files/" + b.dataset.dl + "/download");
    window.open(d.url, "_blank");
  });
}
function showMain() {
  document.getElementById("loginBox").hidden = true;
  document.getElementById("mainBox").hidden = false;
  refresh().catch((e) => log("Error: " + e.message));
}
document.getElementById("login").onclick = async () => {
  try {
    const pw = document.getElementById("pw").value;
    const l = await fetch("/auth/login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ password: pw }) }).then((r) => r.json());
    if (!l.pairing_code) throw new Error(l.error || "login gagal");
    const pair = await fetch("/auth/pair", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ code: l.pairing_code, device_name: navigator.userAgent.slice(0, 40), platform: "web" }) }).then((r) => r.json());
    if (!pair.token) throw new Error(pair.error || "pairing gagal");
    token = pair.token;
    localStorage.setItem("nexcloud_token", token);
    log("Login berhasil, perangkat terdaftar.");
    showMain();
  } catch (e) { log("Error: " + e.message); }
};
document.getElementById("cors").onclick = async () => {
  try { await api("/admin/cors", { method: "POST", body: "{}" }); log("CORS bucket aktif."); }
  catch (e) { log("Error CORS: " + e.message); }
};
document.getElementById("drive").onclick = async () => {
  try {
    const r = await api("/oauth/google/start", { method: "POST", body: "{}" });
    location.href = r.url;
  } catch (e) { log("Error Drive: " + e.message); }
};
document.getElementById("selftest").onclick = async () => {
  try { await api("/admin/selftest", { method: "POST", body: "{}" }); log("Tes server ke B2: OK (PUT+GET presigned jalan)."); }
  catch (e) { log("Tes server ke B2 gagal: " + e.message); }
};
document.getElementById("upload").onclick = async () => {
  const file = document.getElementById("file").files[0];
  if (!file) { log("Pilih file dulu."); return; }
  try {
    log("Upload " + file.name + " (" + file.size + " byte)...");
    const up = await api("/uploads", { method: "POST", body: JSON.stringify({ name: file.name, size: file.size }) });
    if (up.mode === "single") {
      const put = await fetch(up.put_url, { method: "PUT", body: file });
      if (!put.ok) throw new Error("PUT ke B2 gagal: HTTP " + put.status);
      await api("/uploads/" + up.upload_id + "/complete", { method: "POST", body: "{}" });
    } else {
      const parts = [];
      for (let i = 0; i < up.part_count; i++) {
        const chunk = file.slice(i * up.part_size, (i + 1) * up.part_size);
        const p = await api("/uploads/" + up.upload_id + "/parts/" + (i + 1), { method: "POST", body: "{}" });
        const put = await fetch(p.put_url, { method: "PUT", body: chunk });
        if (!put.ok) throw new Error("Part " + (i + 1) + " gagal: HTTP " + put.status);
        parts.push({ part_number: i + 1, etag: put.headers.get("etag") });
        log("Bagian " + (i + 1) + "/" + up.part_count + " selesai.");
      }
      await api("/uploads/" + up.upload_id + "/complete", { method: "POST", body: JSON.stringify({ parts }) });
    }
    log("Upload selesai: " + file.name);
    refresh();
  } catch (e) { log("Error upload: " + e.message); }
};
if (token) showMain();
</script></body></html>`;
