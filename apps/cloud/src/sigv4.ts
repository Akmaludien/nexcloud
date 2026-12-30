// AWS Signature V4 signing for Backblaze B2's S3-compatible API.
// Pure WebCrypto, no dependencies, runs in Workers and Node 20+.

export interface S3Config {
  endpoint: string; // e.g. https://s3.us-west-004.backblazeb2.com
  region: string; // e.g. us-west-004
  bucket: string;
  accessKeyId: string;
  secretAccessKey: string;
}

const enc = new TextEncoder();

async function sha256Hex(data: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", enc.encode(data));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hmac(key: ArrayBuffer | Uint8Array, data: string): Promise<ArrayBuffer> {
  const cryptoKey = await crypto.subtle.importKey(
    "raw",
    key as BufferSource,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  return crypto.subtle.sign("HMAC", cryptoKey, enc.encode(data));
}

function toHex(buf: ArrayBuffer): string {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function signingKey(secret: string, date: string, region: string): Promise<ArrayBuffer> {
  const kDate = await hmac(enc.encode("AWS4" + secret), date);
  const kRegion = await hmac(kDate, region);
  const kService = await hmac(kRegion, "s3");
  return hmac(kService, "aws4_request");
}

function amzDates(now: Date): { amzDate: string; dateStamp: string } {
  const amzDate = now.toISOString().replace(/[:-]|\.\d{3}/g, "");
  return { amzDate, dateStamp: amzDate.slice(0, 8) };
}

function encodePath(key: string): string {
  return key.split("/").map(encodeURIComponent).join("/");
}

/** Presigned URL for one object operation. Expires in `expiresSeconds`. */
export async function presignUrl(
  cfg: S3Config,
  method: "GET" | "PUT",
  key: string,
  expiresSeconds: number,
  query: Record<string, string> = {},
  now: Date = new Date(),
): Promise<string> {
  const { amzDate, dateStamp } = amzDates(now);
  const host = new URL(cfg.endpoint).host;
  const scope = `${dateStamp}/${cfg.region}/s3/aws4_request`;
  const params = new URLSearchParams({
    ...query,
    "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
    "X-Amz-Credential": `${cfg.accessKeyId}/${scope}`,
    "X-Amz-Date": amzDate,
    "X-Amz-Expires": String(expiresSeconds),
    "X-Amz-SignedHeaders": "host",
  });
  params.sort();
  const canonicalUri = `/${cfg.bucket}/${encodePath(key)}`;
  const canonicalRequest = [
    method,
    canonicalUri,
    params.toString(),
    `host:${host}\n`,
    "host",
    "UNSIGNED-PAYLOAD",
  ].join("\n");
  const stringToSign = [
    "AWS4-HMAC-SHA256",
    amzDate,
    scope,
    await sha256Hex(canonicalRequest),
  ].join("\n");
  const signature = toHex(await hmac(await signingKey(cfg.secretAccessKey, dateStamp, cfg.region), stringToSign));
  return `${cfg.endpoint}${canonicalUri}?${params.toString()}&X-Amz-Signature=${signature}`;
}

/** Signed request headers for server-to-B2 calls (multipart initiate/complete/abort). */
export async function signedHeaders(
  cfg: S3Config,
  method: string,
  key: string,
  query: Record<string, string>,
  body: string,
  now: Date = new Date(),
): Promise<Record<string, string>> {
  const { amzDate, dateStamp } = amzDates(now);
  const host = new URL(cfg.endpoint).host;
  const scope = `${dateStamp}/${cfg.region}/s3/aws4_request`;
  const params = new URLSearchParams(query);
  params.sort();
  const payloadHash = await sha256Hex(body);
  const canonicalRequest = [
    method,
    `/${cfg.bucket}/${encodePath(key)}`,
    params.toString(),
    `host:${host}\nx-amz-content-sha256:${payloadHash}\nx-amz-date:${amzDate}\n`,
    "host;x-amz-content-sha256;x-amz-date",
    payloadHash,
  ].join("\n");
  const stringToSign = [
    "AWS4-HMAC-SHA256",
    amzDate,
    scope,
    await sha256Hex(canonicalRequest),
  ].join("\n");
  const signature = toHex(await hmac(await signingKey(cfg.secretAccessKey, dateStamp, cfg.region), stringToSign));
  return {
    Authorization: `AWS4-HMAC-SHA256 Credential=${cfg.accessKeyId}/${scope}, SignedHeaders=host;x-amz-content-sha256;x-amz-date, Signature=${signature}`,
    "x-amz-content-sha256": payloadHash,
    "x-amz-date": amzDate,
  };
}

export function objectUrl(cfg: S3Config, key: string, query: Record<string, string> = {}): string {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  return `${cfg.endpoint}/${cfg.bucket}/${encodePath(key)}${qs ? "?" + qs : ""}`;
}
