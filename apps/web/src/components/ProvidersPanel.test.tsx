import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ProvidersPanel from "./ProvidersPanel";
import { PROVIDER_VIEW, stubFetch } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

const AVAILABILITY = {
  provider_id: "local-hdd",
  status: "online",
  last_health_check: "2026-11-06T10:00:00Z",
  last_seen_online: "2026-11-06T10:00:00Z",
  last_successful_scan: "2026-11-06T09:00:00Z",
  files_total: 3,
  files_fresh: 2,
  files_stale: 1,
  files_available: 2,
  files_offline: 1,
  files_missing: 0,
  as_of: "2026-11-06T10:00:00Z",
};

function stubProviders() {
  return stubFetch((url, init) => {
    if (url.includes("/health-check")) {
      return {
        body: { ...AVAILABILITY, status: "online", reconnected: false },
      };
    }
    if (url.includes("/reconcile")) {
      return {
        body: {
          ...AVAILABILITY,
          status: "online",
          reconnected: true,
          scan_report: { files_new: 1, files_updated: 0, files_missing: 0 },
        },
      };
    }
    if (url.includes("/availability")) return { body: AVAILABILITY };
    if (url.includes("/providers/local-hdd")) return { body: PROVIDER_VIEW };
    if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("ProvidersPanel", () => {
  it("menampilkan daftar provider dengan kapasitas dari API", async () => {
    stubProviders();
    render(<ProvidersPanel />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    expect(screen.getByText(/977 KB total/)).toBeTruthy();
    expect(screen.getByText("Online")).toBeTruthy();
  });

  it("klik provider memuat detail + availability", async () => {
    stubProviders();
    render(<ProvidersPanel />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    fireEvent.click(screen.getByText("My Laptop HDD"));
    await waitFor(() =>
      expect(screen.getByText("Detail provider: local-hdd")).toBeTruthy(),
    );
    expect(screen.getByText(/File terindeks/)).toBeTruthy();
  });

  it("health check memanggil POST dan menampilkan hasil", async () => {
    const { calls } = stubProviders();
    render(<ProvidersPanel />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    fireEvent.click(screen.getByText("My Laptop HDD"));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Health check" })).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Health check" }));
    await waitFor(() =>
      expect(
        calls.some(
          (c) =>
            c.url.includes("/providers/local-hdd/health-check") &&
            c.init?.method === "POST",
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByText(/Health check berhasil/)).toBeTruthy(),
    );
  });

  it("reconcile saat offline menampilkan error 503 dari backend", async () => {
    stubFetch((url, init) => {
      if (url.includes("/reconcile")) {
        return {
          status: 503,
          body: { detail: "provider local-hdd is offline: reconciliation needs it online" },
        };
      }
      if (url.includes("/availability")) return { body: AVAILABILITY };
      if (url.includes("/providers/local-hdd")) {
        return { body: { ...PROVIDER_VIEW, status: "offline" } };
      }
      if (url.includes("/providers")) {
        return { body: { providers: [{ ...PROVIDER_VIEW, status: "offline" }] } };
      }
      return { status: 404, body: { detail: "not found" } };
    });
    render(<ProvidersPanel />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    fireEvent.click(screen.getByText("My Laptop HDD"));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Reconcile" })).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Reconcile" }));
    await waitFor(() =>
      expect(screen.getByText(/reconciliation needs it online/)).toBeTruthy(),
    );
  });

  it("modal tambah akun cloud membuka form dan memanggil POST connect", async () => {
    const { calls } = stubFetch((url, init) => {
      if (url.includes("/providers/connect")) {
        return {
          body: {
            id: "gdrive-test-123",
            name: "Google Drive Utama",
            type: "gdrive",
            status: "online",
            total_bytes: 15 * 1024 * 1024 * 1024,
            used_bytes: 1024 * 1024 * 1024,
            free_bytes: 14 * 1024 * 1024 * 1024,
            enabled: true,
            priority: 0,
            remote_name: null,
            last_health_check: "2026-11-07T00:00:00Z",
            last_seen_online: "2026-11-07T00:00:00Z",
            last_successful_scan: null,
            quota_status: "ok",
          },
        };
      }
      if (url.includes("/availability")) return { body: AVAILABILITY };
      if (url.includes("/providers/local-hdd")) return { body: PROVIDER_VIEW };
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      return { status: 404, body: { detail: "not found" } };
    });

    render(<ProvidersPanel />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());

    // Click Tambah Akun Cloud button
    fireEvent.click(screen.getByRole("button", { name: "+ Tambah Akun Cloud" }));
    expect(screen.getByText("Tambah Akun Cloud")).toBeTruthy();

    // Select Google Drive tab
    fireEvent.click(screen.getByRole("button", { name: "Google Drive" }));
    expect(screen.getByPlaceholderText("contoh: Google Drive Kerja")).toBeTruthy();

    // Fill in form
    fireEvent.change(screen.getByPlaceholderText("contoh: Google Drive Kerja"), {
      target: { value: "Google Drive Utama" },
    });
    fireEvent.change(screen.getByPlaceholderText("contoh: 123456789-abc.apps.googleusercontent.com"), {
      target: { value: "mock-client-id" },
    });
    fireEvent.change(screen.getByPlaceholderText("Client secret OAuth Google Cloud Console"), {
      target: { value: "mock-client-secret" },
    });
    fireEvent.change(screen.getByPlaceholderText("1//04... (token refresh offline OAuth)"), {
      target: { value: "mock-refresh-token" },
    });

    // Submit form
    fireEvent.click(screen.getByRole("button", { name: "Hubungkan Akun" }));

    // Verify API called
    await waitFor(() => {
      const call = calls.find((c) => c.url.includes("/providers/connect"));
      expect(call).toBeDefined();
      expect(call?.init?.method).toBe("POST");
      const body = JSON.parse(call?.init?.body as string);
      expect(body.type).toBe("gdrive");
      expect(body.name).toBe("Google Drive Utama");
      expect(body.client_id).toBe("mock-client-id");
      expect(body.refresh_token).toBe("mock-refresh-token");
    });

    // Verify notice displayed
    await waitFor(() => {
      expect(screen.getByText(/Akun Google Drive Utama berhasil terhubung/)).toBeTruthy();
    });
  });
});
