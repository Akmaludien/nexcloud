// Google Drive provider (Fase E), multi-account. Each Google account has
// its own refresh token row; access tokens are minted per request.

export interface DriveEnv {
  DB: D1Database;
  GOOGLE_CLIENT_ID?: string;
  GOOGLE_CLIENT_SECRET?: string;
}

export interface GoogleAccount {
  id: string;
  label: string;
  email: string;
  refresh_token: string;
  folder_id: string | null;
  created_at: string;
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

export async function listGoogleAccounts(env: DriveEnv): Promise<GoogleAccount[]> {
  const rows = await env.DB.prepare(
    "SELECT id, label, email, refresh_token, folder_id, created_at FROM google_accounts ORDER BY created_at",
  ).all<GoogleAccount>();
  return rows.results;
}

export async function getGoogleAccount(
  env: DriveEnv,
  id: string,
): Promise<GoogleAccount | null> {
  return env.DB.prepare(
    "SELECT id, label, email, refresh_token, folder_id, created_at FROM google_accounts WHERE id = ?",
  )
    .bind(id)
    .first<GoogleAccount>();
}

export async function driveConnected(env: DriveEnv): Promise<boolean> {
  const row = await env.DB.prepare("SELECT COUNT(*) AS n FROM google_accounts").first<{
    n: number;
  }>();
  return (row?.n ?? 0) > 0;
}

export async function driveAccessToken(
  env: DriveEnv,
  account: GoogleAccount,
): Promise<string> {
  if (!env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) {
    throw new Error("kredensial Google belum dipasang di Worker");
  }
  const res = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: env.GOOGLE_CLIENT_ID,
      client_secret: env.GOOGLE_CLIENT_SECRET,
      refresh_token: account.refresh_token,
      grant_type: "refresh_token",
    }),
  });
  const data = (await res.json().catch(() => ({}))) as {
    access_token?: string;
    error?: string;
  };
  if (!res.ok || !data.access_token) {
    throw new Error(`token Drive ${account.label} gagal: ${data.error ?? res.status}`);
  }
  return data.access_token;
}

export async function driveAbout(
  env: DriveEnv,
  account: GoogleAccount,
): Promise<{ email: string; used: number; total: number } | null> {
  try {
    const token = await driveAccessToken(env, account);
    const res = await fetch(
      "https://www.googleapis.com/drive/v3/about?fields=storageQuota,user(emailAddress)",
      { headers: { authorization: `Bearer ${token}` } },
    );
    if (!res.ok) return null;
    const data = (await res.json()) as {
      storageQuota?: { usage?: string; limit?: string };
      user?: { emailAddress?: string };
    };
    return {
      email: data.user?.emailAddress ?? account.email,
      used: Number(data.storageQuota?.usage ?? 0),
      total: Number(data.storageQuota?.limit ?? 15 * 1024 * 1024 * 1024),
    };
  } catch {
    return null;
  }
}

// Picks the connected account with the most free space that fits the file.
export async function pickDriveAccount(
  env: DriveEnv,
  size: number,
): Promise<GoogleAccount | null> {
  const accounts = await listGoogleAccounts(env);
  let best: { account: GoogleAccount; free: number } | null = null;
  for (const account of accounts) {
    const about = await driveAbout(env, account);
    if (!about) continue;
    const free = about.total - about.used;
    if (free >= size && (!best || free > best.free)) best = { account, free };
  }
  return best?.account ?? null;
}

export async function driveResumableSession(
  env: DriveEnv,
  account: GoogleAccount,
  name: string,
  size: number,
): Promise<string> {
  const token = await driveAccessToken(env, account);
  const folderId = await driveFolderId(env, account, token);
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
    throw new Error(`sesi upload Drive ${account.label} gagal: HTTP ${res.status}`);
  }
  return location;
}

async function driveFolderId(
  env: DriveEnv,
  account: GoogleAccount,
  token: string,
): Promise<string> {
  if (account.folder_id) return account.folder_id;
  const res = await fetch("https://www.googleapis.com/drive/v3/files", {
    method: "POST",
    headers: { authorization: `Bearer ${token}`, "content-type": "application/json" },
    body: JSON.stringify({
      name: "NexCloud",
      mimeType: "application/vnd.google-apps.folder",
    }),
  });
  const data = (await res.json().catch(() => ({}))) as { id?: string };
  if (!res.ok || !data.id) {
    throw new Error(`folder Drive ${account.label} gagal dibuat: HTTP ${res.status}`);
  }
  await env.DB.prepare("UPDATE google_accounts SET folder_id = ? WHERE id = ?")
    .bind(data.id, account.id)
    .run();
  return data.id;
}

export async function driveDownload(
  env: DriveEnv,
  account: GoogleAccount,
  driveFileId: string,
): Promise<Response> {
  const token = await driveAccessToken(env, account);
  return fetch(
    `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(driveFileId)}?alt=media`,
    { headers: { authorization: `Bearer ${token}` } },
  );
}
