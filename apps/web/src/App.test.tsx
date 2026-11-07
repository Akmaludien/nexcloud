import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import {
  CAPABILITIES,
  FILE_A,
  HEALTH,
  METADATA_STATUS,
  PROVIDER_VIEW,
  stubFetch,
} from "./test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

/** Mock gabungan untuk shell App + Dashboard (tab default). */
function stubAppFetch(auth: {
  authenticated: boolean;
  setup_required: boolean;
} = { authenticated: true, setup_required: false }) {
  return stubFetch((url) => {
    if (url.includes("/auth/session")) {
      return { body: { ...auth, expires_at: "2026-11-13T00:00:00Z" } };
    }
    if (url.includes("/system/health")) return { body: HEALTH };
    if (url.includes("/system/capabilities")) return { body: CAPABILITIES };
    if (url.includes("/system/metadata-status")) return { body: METADATA_STATUS };
    if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
    if (url.includes("/files")) {
      return {
        body: {
          items: [FILE_A],
          folders: [],
          total: 1,
          limit: 50,
          offset: 0,
          provider_id: null,
          folder_id: null,
          providers: [],
        },
      };
    }
    if (url.includes("/transfers")) {
      return { body: { items: [], total: 0, limit: 50, offset: 0 } };
    }
    if (url.includes("/routing/rules")) {
      return {
        body: {
          default_provider_id: null,
          min_free_bytes: 0,
          provider_priorities: { "local-hdd": 0 },
        },
      };
    }
    if (url.includes("/search")) {
      return { body: { query: "", provider_id: null, count: 0, results: [], providers: [] } };
    }
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("App: shell Phase 8", () => {
  it("menampilkan tab + dashboard dengan data live saat backend online", async () => {
    stubAppFetch();
    render(<App />);
    await waitFor(() => expect(screen.getByText(/Backend online/)).toBeTruthy());
    expect(screen.getByText(/backend v0.8.0/)).toBeTruthy();
    for (const label of ["Dashboard", "File", "Cari", "Provider", "Transfer", "Pengaturan"]) {
      expect(screen.getByRole("button", { name: label })).toBeTruthy();
    }
    // Dashboard (tab default) menampilkan provider dari API.
    await waitFor(() => expect(screen.getByText("My Laptop HDD")).toBeTruthy());
  });

  it("pindah tab File menampilkan file browser", async () => {
    stubAppFetch();
    render(<App />);
    await waitFor(() => expect(screen.getByText(/Backend online/)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "File" }));
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
  });

  it("menampilkan Backend offline saat fetch gagal", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("down"))));
    render(<App />);
    await waitFor(() =>
      expect(screen.getAllByText(/Backend offline/).length).toBeGreaterThan(0),
    );
    expect(screen.queryByText("Dashboard")).toBeNull();
  });

  it("menampilkan layar login saat belum terotentikasi", async () => {
    stubAppFetch({ authenticated: false, setup_required: false });
    render(<App />);
    await waitFor(() =>
      expect(screen.getByText("Masuk ke NexCloud")).toBeTruthy(),
    );
    // Tab tidak tampil sebelum login.
    expect(screen.queryByRole("button", { name: "File" })).toBeNull();
  });

  it("menampilkan layar setup saat password belum diatur", async () => {
    stubAppFetch({ authenticated: false, setup_required: true });
    render(<App />);
    await waitFor(() =>
      expect(screen.getByText("Atur password pertama kali")).toBeTruthy(),
    );
    expect(screen.getByLabelText("Konfirmasi password")).toBeTruthy();
  });

  it("tombol Keluar memanggil logout lalu kembali ke layar login", async () => {
    const { calls } = stubFetch((url, init) => {
      if (url.includes("/auth/session")) {
        // Panggilan pertama: terotentikasi; setelah logout: tidak.
        const loggedOut = calls.some((c) =>
          c.url.includes("/auth/logout"),
        );
        return {
          body: {
            authenticated: !loggedOut,
            setup_required: false,
            expires_at: "2026-11-13T00:00:00Z",
          },
        };
      }
      if (url.includes("/auth/logout")) return { body: { logged_out: true } };
      if (url.includes("/system/health")) return { body: HEALTH };
      if (url.includes("/system/capabilities")) return { body: CAPABILITIES };
      if (url.includes("/system/metadata-status"))
        return { body: METADATA_STATUS };
      if (url.includes("/providers"))
        return { body: { providers: [PROVIDER_VIEW] } };
      return { status: 404, body: { detail: "not found" } };
    });
    render(<App />);
    await waitFor(() => expect(screen.getByText(/Backend online/)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Keluar" }));
    await waitFor(() =>
      expect(screen.getByText("Masuk ke NexCloud")).toBeTruthy(),
    );
    expect(calls.some((c) => c.url.includes("/auth/logout"))).toBe(true);
  });
});
