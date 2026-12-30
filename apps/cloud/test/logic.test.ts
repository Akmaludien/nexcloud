import assert from "node:assert/strict";
import test from "node:test";

import { hashPassword, newPairingCode, verifyPassword } from "../src/auth.ts";
import { quotaAllows } from "../src/index.ts";
import { presignUrl, signedHeaders, type S3Config } from "../src/sigv4.ts";

const cfg: S3Config = {
  endpoint: "https://s3.us-west-004.backblazeb2.com",
  region: "us-west-004",
  bucket: "nexcloud-test",
  accessKeyId: "test-key-id",
  secretAccessKey: "test-secret",
};

test("password hash verifies and rejects wrong password", async () => {
  const stored = await hashPassword("kata-sandi-panjang", 1_000);
  assert.equal(await verifyPassword("kata-sandi-panjang", stored), true);
  assert.equal(await verifyPassword("salah", stored), false);
  assert.equal(await verifyPassword("kata-sandi-panjang", "format-rusak"), false);
});

test("pairing code is always 6 digits", () => {
  for (let i = 0; i < 200; i++) assert.match(newPairingCode(), /^\d{6}$/);
});

test("quota gate stops uploads at the cap", () => {
  const quota = 9.5 * 1024 ** 3;
  assert.equal(quotaAllows(0, 1024, quota), true);
  assert.equal(quotaAllows(quota - 10, 10, quota), true);
  assert.equal(quotaAllows(quota - 10, 11, quota), false);
  assert.equal(quotaAllows(0, -1, quota), false);
});

test("presigned URL is deterministic and carries SigV4 params", async () => {
  const now = new Date("2026-12-29T13:00:00Z");
  const a = await presignUrl(cfg, "PUT", "files/abc/foto liburan.jpg", 900, {}, now);
  const b = await presignUrl(cfg, "PUT", "files/abc/foto liburan.jpg", 900, {}, now);
  assert.equal(a, b);
  assert.match(a, /^https:\/\/s3\.us-west-004\.backblazeb2\.com\/nexcloud-test\/files\/abc\/foto%20liburan\.jpg\?/);
  assert.match(a, /X-Amz-Algorithm=AWS4-HMAC-SHA256/);
  assert.match(a, /X-Amz-Expires=900/);
  assert.match(a, /X-Amz-Signature=[0-9a-f]{64}$/);
});

test("multipart part presign includes partNumber and uploadId", async () => {
  const url = await presignUrl(cfg, "PUT", "files/x/big.bin", 900, {
    partNumber: "3",
    uploadId: "upload-123",
  });
  assert.match(url, /partNumber=3/);
  assert.match(url, /uploadId=upload-123/);
});

test("signed headers for server-to-B2 calls", async () => {
  const headers = await signedHeaders(cfg, "POST", "files/x/big.bin", { uploads: "" }, "");
  assert.match(headers.Authorization, /^AWS4-HMAC-SHA256 Credential=test-key-id\//);
  assert.match(headers["x-amz-content-sha256"], /^[0-9a-f]{64}$/);
});
