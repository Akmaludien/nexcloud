// Deploy NexCloud cloud Worker + D1 through the Muse Cloudflare connector.
// Secrets are NOT handled here: ADMIN_PASSWORD_HASH, B2_KEY_ID, B2_APP_KEY
// are set by the owner in the Cloudflare dashboard after deploy.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const bundle = readFileSync(new URL("../dist/worker.js", import.meta.url), "utf8");
const schema = readFileSync(new URL("../schema.sql", import.meta.url), "utf8");
const statements = schema
  .split(";")
  .map((s) => s.replace(/--.*$/gm, "").trim())
  .filter(Boolean);

const code = `
async () => {
  const accounts = await cloudflare.request({ method: "GET", path: "/accounts" });
  const account = accounts.result[0];
  const accountIdLocal = account.id;

  const dbs = await cloudflare.request({ method: "GET", path: "/accounts/" + accountIdLocal + "/d1/database" });
  let db = (dbs.result || []).find((d) => d.name === "nexcloud");
  if (!db) {
    const created = await cloudflare.request({
      method: "POST",
      path: "/accounts/" + accountIdLocal + "/d1/database",
      body: { name: "nexcloud" },
    });
    db = created.result;
  }

  const statements = ${JSON.stringify(statements)};
  for (const sql of statements) {
    await cloudflare.request({
      method: "POST",
      path: "/accounts/" + accountIdLocal + "/d1/database/" + db.uuid + "/query",
      body: { sql },
    });
  }

  const metadata = {
    keep_bindings: ["secret_text", "plain_text", "d1"],
    main_module: "worker.js",
    compatibility_date: "2026-12-01",
    bindings: [
      { type: "d1", name: "DB", id: db.uuid },
      { type: "plain_text", name: "B2_ENDPOINT", text: "https://s3.us-east-005.backblazeb2.com" },
      { type: "plain_text", name: "B2_REGION", text: "us-east-005" },
      { type: "plain_text", name: "B2_BUCKET", text: "nexcloud-joko" },
      { type: "plain_text", name: "QUOTA_BYTES", text: "10200547328" },
    ],
  };
  const form = new FormData();
  form.append("metadata", new Blob([JSON.stringify(metadata)], { type: "application/json" }));
  form.append("worker.js", new Blob([${JSON.stringify(bundle)}], { type: "application/javascript+module" }), "worker.js");
  const uploaded = await cloudflare.request({
    method: "PUT",
    path: "/accounts/" + accountIdLocal + "/workers/scripts/nexcloud-cloud",
    body: form,
  });

  await cloudflare.request({
    method: "POST",
    path: "/accounts/" + accountIdLocal + "/workers/scripts/nexcloud-cloud/subdomain",
    body: { enabled: true },
  });
  const sub = await cloudflare.request({
    method: "GET",
    path: "/accounts/" + accountIdLocal + "/workers/subdomain",
  });

  return {
    account_name: account.name,
    d1_database_id: db.uuid,
    worker_id: uploaded.result && uploaded.result.id,
    url: "https://nexcloud-cloud." + sub.result.subdomain + ".workers.dev",
  };
}
`;

const out = execFileSync(
  "/opt/hatch/bin/cloudflare",
  ["execute", "--arguments-json", JSON.stringify({ code })],
  { encoding: "utf8", maxBuffer: 10 * 1024 * 1024 },
);
console.log(out);
