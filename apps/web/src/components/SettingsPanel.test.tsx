import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import SettingsPanel from "./SettingsPanel";
import { PROVIDER_VIEW, stubFetch } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

const RULES = {
  default_provider_id: null,
  min_free_bytes: 0,
  provider_priorities: { "local-hdd": 0 },
};

const DECISION = {
  provider_id: "local-hdd",
  mode: "automatic",
  reason: "provider local-hdd dipilih (skor tertinggi)",
  size_bytes: null,
  preview: true,
  candidates: [
    {
      provider_id: "local-hdd",
      eligible: true,
      reasons: ["online", "kapasitas cukup"],
      status: "online",
      enabled: true,
      free_bytes: 600000,
      total_bytes: 1000000,
      max_file_size_bytes: null,
      priority: 0,
      score: 60.0,
    },
  ],
};

function stubSettings() {
  return stubFetch((url, init) => {
    if (url.includes("/routing/decision")) return { body: DECISION };
    if (url.includes("/routing/rules")) {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body ?? "{}")) as Record<string, unknown>;
        return {
          body: {
            default_provider_id: body.default_provider_id ?? null,
            min_free_bytes: body.min_free_bytes ?? 0,
            provider_priorities: body.provider_priorities ?? { "local-hdd": 0 },
          },
        };
      }
      return { body: RULES };
    }
    if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("SettingsPanel", () => {
  it("memuat aturan routing dan menampilkan prioritas provider", async () => {
    stubSettings();
    render(<SettingsPanel />);
    await waitFor(() =>
      expect(screen.getByText("Pengaturan routing")).toBeTruthy(),
    );
    expect(screen.getByLabelText("Prioritas My Laptop HDD")).toBeTruthy();
    expect(
      screen.getByLabelText("Provider default (preferensi; bila tidak eligible, scoring jalan seperti biasa)"),
    ).toBeTruthy();
  });

  it("menyimpan aturan memanggil POST /routing/rules", async () => {
    const { calls } = stubSettings();
    render(<SettingsPanel />);
    await waitFor(() =>
      expect(screen.getByLabelText("Prioritas My Laptop HDD")).toBeTruthy(),
    );
    fireEvent.change(screen.getByLabelText("Prioritas My Laptop HDD"), {
      target: { value: "5" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Simpan aturan" }));
    await waitFor(() =>
      expect(
        calls.some(
          (c) =>
            c.url.includes("/routing/rules") && c.init?.method === "POST",
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByText("Aturan routing tersimpan.")).toBeTruthy(),
    );
  });

  it("preview keputusan menampilkan provider terpilih + kandidat", async () => {
    stubSettings();
    render(<SettingsPanel />);
    await waitFor(() =>
      expect(screen.getByLabelText("Prioritas My Laptop HDD")).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Lihat keputusan" }));
    await waitFor(() =>
      expect(screen.getByText(/Provider terpilih:/)).toBeTruthy(),
    );
    // "local-hdd" muncul di baris terpilih DAN di tabel kandidat.
    expect(screen.getAllByText("local-hdd").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/skor tertinggi/)).toBeTruthy();
    expect(screen.getByText("60.0")).toBeTruthy();
  });

  it("preview yang gagal menampilkan error backend", async () => {
    stubFetch((url, init) => {
      if (url.includes("/routing/decision")) {
        return { status: 404, body: { detail: "unknown provider: nope" } };
      }
      if (url.includes("/routing/rules")) return { body: RULES };
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      return { status: 404, body: { detail: "not found" } };
    });
    render(<SettingsPanel />);
    await waitFor(() =>
      expect(screen.getByLabelText("Prioritas My Laptop HDD")).toBeTruthy(),
    );
    fireEvent.change(screen.getByLabelText("Override provider preview"), {
      target: { value: "local-hdd" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Lihat keputusan" }));
    await waitFor(() =>
      expect(screen.getByText("unknown provider: nope")).toBeTruthy(),
    );
  });

  it("ganti password: sukses menampilkan notice + password lama salah menampilkan error", async () => {
    const { calls } = stubFetch((url, init) => {
      if (url.includes("/auth/change-password")) {
        const body = JSON.parse(String(init?.body ?? "{}")) as {
          current_password?: string;
        };
        if (body.current_password === "password-lama-123") {
          return {
            body: { changed: true, re_login_required: true },
          };
        }
        return { status: 401, body: { detail: "password saat ini salah" } };
      }
      if (url.includes("/routing/rules")) return { body: RULES };
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      return { status: 404, body: { detail: "not found" } };
    });
    render(<SettingsPanel />);
    await waitFor(() =>
      expect(screen.getByLabelText("Password saat ini")).toBeTruthy(),
    );
    fireEvent.change(screen.getByLabelText("Password saat ini"), {
      target: { value: "password-salah" },
    });
    fireEvent.change(screen.getByLabelText(/Password baru \(minimal/), {
      target: { value: "password-baru-1234" },
    });
    fireEvent.change(screen.getByLabelText("Konfirmasi password baru"), {
      target: { value: "password-baru-1234" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ganti password" }));
    await waitFor(() =>
      expect(screen.getByText("password saat ini salah")).toBeTruthy(),
    );
    fireEvent.change(screen.getByLabelText("Password saat ini"), {
      target: { value: "password-lama-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ganti password" }));
    await waitFor(() =>
      expect(screen.getByText(/Password diganti/)).toBeTruthy(),
    );
    expect(calls.some((c) => c.url.includes("/auth/change-password"))).toBe(
      true,
    );
  });
});
