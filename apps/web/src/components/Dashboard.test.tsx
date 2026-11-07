import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Dashboard from "./Dashboard";
import {
  CAPABILITIES,
  HEALTH,
  METADATA_STATUS,
  PROVIDER_VIEW,
  stubFetch,
} from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubDashboard(overrides: { provider?: typeof PROVIDER_VIEW } = {}) {
  const provider = overrides.provider ?? PROVIDER_VIEW;
  return stubFetch((url) => {
    if (url.includes("/system/health")) return { body: HEALTH };
    if (url.includes("/system/capabilities")) return { body: CAPABILITIES };
    if (url.includes("/system/metadata-status")) return { body: METADATA_STATUS };
    if (url.includes("/providers")) return { body: { providers: [provider] } };
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("Dashboard", () => {
  it("menampilkan status backend, provider, dan ringkasan metadata dari API", async () => {
    stubDashboard();
    render(<Dashboard />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    expect(screen.getByText("0.8.0")).toBeTruthy();
    // Kapasitas dari API: total 1.000.000 byte -> 977 KB (dibulatkan).
    expect(screen.getAllByText(/977 KB/).length).toBeGreaterThan(0);
    // Ringkasan metadata: total 3, segar 2, stale 1.
    expect(screen.getByText("Total file terindeks")).toBeTruthy();
  });

  it("menampilkan peringatan jelas saat provider offline (stale ≠ tersedia)", async () => {
    stubDashboard({
      provider: { ...PROVIDER_VIEW, status: "offline", message: "root tidak tersedia" },
    });
    render(<Dashboard />);
    await waitFor(() =>
      expect(screen.getByText(/sedang offline/)).toBeTruthy(),
    );
    expect(
      screen.getByText(/Metadata dari provider offline hanyalah cache/),
    ).toBeTruthy();
    expect(screen.getByText("Offline")).toBeTruthy();
  });

  it("menampilkan error + tombol coba lagi saat API gagal", async () => {
    stubFetch(() => ({ status: 500, body: { detail: "boom" } }));
    render(<Dashboard />);
    await waitFor(() =>
      expect(screen.getByText("Terjadi kesalahan")).toBeTruthy(),
    );
    expect(screen.getByText("boom")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Coba lagi" })).toBeTruthy();
  });

  it("tombol Refresh memuat ulang data", async () => {
    const { calls } = stubDashboard();
    render(<Dashboard />);
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
    const before = calls.filter((c) => c.url.includes("/system/health")).length;
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() =>
      expect(
        calls.filter((c) => c.url.includes("/system/health")).length,
      ).toBeGreaterThan(before),
    );
  });

  it("menampilkan empty state ringkasan metadata saat files_total === 0", async () => {
    stubFetch((url) => {
      if (url.includes("/system/health")) return { body: HEALTH };
      if (url.includes("/system/capabilities")) return { body: CAPABILITIES };
      if (url.includes("/system/metadata-status")) {
        return {
          body: {
            ...METADATA_STATUS,
            files_total: 0,
            files_fresh: 0,
            files_stale: 0,
            files_available: 0,
          },
        };
      }
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      return { status: 404, body: { detail: "not found" } };
    });
    const onNavigate = vi.fn();
    render(<Dashboard onNavigate={onNavigate} />);
    await waitFor(() =>
      expect(screen.getByText("Belum ada file terindeks")).toBeTruthy(),
    );
    expect(screen.getByRole("button", { name: "Upload file pertama" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Jalankan reindex" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Upload file pertama" }));
    expect(onNavigate).toHaveBeenCalledWith("files");
  });
});
