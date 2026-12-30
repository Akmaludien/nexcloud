// Google Drive provider (Fase E). OAuth refresh token lives in D1 settings;
// access tokens are minted per request and never stored.

export interface DriveEnv {
  DB: D1Database;
  GOOGLE_CLIENT_ID?: string;
  GOOGLE_CLIENT_SECRET?: string;
}

export async function getSetting(env: DriveEnv, key: string): Promise<string | null> {
  const row = await env.DB.prepare("SELECT value FROM settings WHERE key = ?")
    .bind(key)
    .first<{ value: string }>();
  return row?.value ?? null;
}

export async function setSetting(env: DriveEnv, key: string, value: string): Promise<void> {
  await env.DB.prepare(
    "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) " +
      "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
  )
    .bind(key, value, new Date().toISOString())
    .run();
}

export async function driveConnected(env: DriveEnv): Promise<boolean> {
  return Boolean(await getSetting(env, "google_refresh_token"));
}

export async function driveAccessToken(env: DriveEnv): Promise<string> {
  const refresh = await getSetting(env, "google_refresh_token");
  if (!refresh || !env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) {
    throw new Error("Google Drive belum terhubung");
  }
  const res = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: env.GOOGLE_CLIENT_ID,
      client_secret: env.GOOGLE_CLIENT_SECRET,
      refresh_token: refresh,
      grant_type: "refresh_token",
    }),
  });
  const data = (await res.json().catch(() => ({}))) as { access_token?: string; error?: string };
  if (!res.ok || !data.access_token) {
    throw new Error(`token Drive gagal: ${data.error ?? res.status}`);
  }
  return data.access_token;
}

export async function driveQuota(env: DriveEnv): Promise<{ used: number; total: number } | null> {
  try {
    const token = await driveAccessToken(env);
    const res = await fetch(
      "https://www.googleapis.com/drive/v3/about?fields=storageQuota,user(emailAddress)",
      { headers: { authorization: `Bearer ${token}` } },
    );
    if (!res.ok) return null;
    const data = (await res.json()) as {
      storageQuota?: { usage?: string; limit?: string };
    };
    return {
      used: Number(data.storageQuota?.usage ?? 0),
      total: Number(data.storageQuota?.limit ?? 15 * 1024 * 1024 * 1024),
    };
  } catch {
    return null;
  }
}

// Starts a resumable upload session; the client PUTs bytes straight to
// Google, in one request or in 8 MB chunks with Content-Range.
export async function driveResumableSession(
  env: DriveEnv,
  name: string,
  size: number,
): Promise<string> {
  const token = await driveAccessToken(env);
  const folderId = await driveFolderId(env, token);
  const res = await fetch(
    "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable",
    {
      method: "POST",
      headers: {
        authorization: `Bearer ${token}`,
        "content-type": "application/json",
        "x-upload-content-length": String(size),
      },
      body: JSON.stringify({ name, parents: [folderId] }),
    },
  );
  const location = res.headers.get("location");
  if (!res.ok || !location) {
    throw new Error(`sesi upload Drive gagal: HTTP ${res.status}`);
  }
  return location;
}

async function driveFolderId(env: DriveEnv, token: string): Promise<string> {
  const existing = await getSetting(env, "google_folder_id");
  if (existing) return existing;
  const res = await fetch("https://www.googleapis.com/drive/v3/files", {
    method: "POST",
    headers: { authorization: `Bearer ${token}`, "content-type": "application/json" },
    body: JSON.stringify({
      name: "NexCloud",
      mimeType: "application/vnd.google-apps.folder",
    }),
  });
  const data = (await res.json().catch(() => ({}))) as { id?: string };
  if (!res.ok || !data.id) throw new Error(`folder Drive gagal dibuat: HTTP ${res.status}`);
  await setSetting(env, "google_folder_id", data.id);
  return data.id;
}

export async function driveDownload(env: DriveEnv, driveFileId: string): Promise<Response> {
  const token = await driveAccessToken(env);
  return fetch(
    `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(driveFileId)}?alt=media`,
    { headers: { authorization: `Bearer ${token}` } },
  );
}
