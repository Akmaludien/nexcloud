import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import TransfersPanel from "./TransfersPanel";
import { stubFetch } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

const FAILED_RENAME = {
  id: "tr-1",
  source_provider_id: "local-hdd",
  destination_provider_id: null,
  source_file_id: "file-a",
  destination_file_id: null,
  transfer_type: "rename",
  status: "failed",
  bytes_transferred: 0,
  total_bytes: null,
  verification_status: null,
  error_message: "destination already exists",
  retry_payload: '{"new_name": "baru.txt"}',
  created_at: "2026-11-06T10:00:00Z",
  updated_at: "2026-11-06T10:00:00Z",
};

const COMPLETED_UPLOAD = {
  ...FAILED_RENAME,
  id: "tr-2",
  transfer_type: "upload",
  status: "completed",
  error_message: null,
  retry_payload: null,
};

function stubTransfers(handlers: { retryStatus?: number; cancelStatus?: number } = {}) {
  return stubFetch((url, init) => {
    if (url.includes("/retry")) {
      if (handlers.retryStatus && handlers.retryStatus >= 400) {
        return {
          status: handlers.retryStatus,
          body: { detail: "upload cannot be retried server-side" },
        };
      }
      return {
        body: { ...FAILED_RENAME, id: "tr-3", status: "completed" },
      };
    }
    if (url.includes("/cancel")) {
      if (handlers.cancelStatus && handlers.cancelStatus >= 400) {
        return { status: handlers.cancelStatus, body: { detail: "transfer already completed" } };
      }
      return { body: { ...FAILED_RENAME, status: "cancelled" } };
    }
    if (url.includes("/transfers")) {
      return {
        body: { items: [FAILED_RENAME, COMPLETED_UPLOAD], total: 2, limit: 50, offset: 0 },
      };
    }
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("TransfersPanel", () => {
  it("menampilkan riwayat transfer dengan status + error", async () => {
    stubTransfers();
    render(<TransfersPanel />);
    // Dua baris transfer; teks jenis/status juga muncul di <option>
    // filter, jadi assert lewat jumlah elemen, bukan getByText tunggal.
    await waitFor(() =>
      expect(screen.getAllByRole("listitem").length).toBe(2),
    );
    expect(screen.getAllByText("Rename").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("Upload").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("Gagal").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("Selesai").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/destination already exists/)).toBeTruthy();
  });

  it("retry pada transfer gagal memanggil POST retry dan menampilkan hasil", async () => {
    const { calls } = stubTransfers();
    render(<TransfersPanel />);
    await waitFor(() =>
      expect(screen.getAllByRole("listitem").length).toBe(2),
    );
    const retryButtons = screen.getAllByRole("button", { name: "Retry" });
    fireEvent.click(retryButtons[0]);
    await waitFor(() =>
      expect(
        calls.some(
          (c) => c.url.includes("/transfers/tr-1/retry") && c.init?.method === "POST",
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByText(/Retry berhasil/)).toBeTruthy(),
    );
  });

  it("retry upload yang ditolak backend (409) menampilkan pesan error jujur", async () => {
    stubTransfers({ retryStatus: 409 });
    render(<TransfersPanel />);
    await waitFor(() =>
      expect(screen.getAllByRole("listitem").length).toBe(2),
    );
    const retryButtons = screen.getAllByRole("button", { name: "Retry" });
    fireEvent.click(retryButtons[0]);
    await waitFor(() =>
      expect(screen.getByText("upload cannot be retried server-side")).toBeTruthy(),
    );
  });

  it("tombol Retry dinonaktifkan untuk transfer completed", async () => {
    stubTransfers();
    render(<TransfersPanel />);
    await waitFor(() =>
      expect(screen.getAllByRole("listitem").length).toBe(2),
    );
    const retryButtons = screen.getAllByRole("button", { name: "Retry" });
    // Baris kedua = upload completed -> tombolnya disabled.
    expect((retryButtons[1] as HTMLButtonElement).disabled).toBe(true);
  });

  it("filter status memuat ulang daftar dengan query status", async () => {
    const { calls } = stubTransfers();
    render(<TransfersPanel />);
    await waitFor(() =>
      expect(screen.getAllByRole("listitem").length).toBe(2),
    );
    fireEvent.change(screen.getByLabelText("Filter status transfer"), {
      target: { value: "failed" },
    });
    await waitFor(() =>
      expect(calls.some((c) => c.url.includes("status=failed"))).toBe(true),
    );
  });
});
