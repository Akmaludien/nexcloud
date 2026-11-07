import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import SearchPanel from "./SearchPanel";
import { FILE_A, PROVIDER_VIEW, stubFetch } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubSearch() {
  return stubFetch((url, init) => {
    if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
    if (url.includes("/search/reindex")) {
      return {
        body: {
          full: false,
          providers: [
            {
              provider_id: "local-hdd",
              status: "completed",
              files_seen: 3,
              files_new: 1,
              files_updated: 0,
              files_missing: 0,
              folders_seen: 1,
              errors: [],
            },
          ],
        },
      };
    }
    if (url.includes("/search")) {
      return {
        body: {
          query: "laporan",
          provider_id: null,
          count: 1,
          results: [FILE_A],
          providers: [],
        },
      };
    }
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("SearchPanel", () => {
  it("pencarian menampilkan hasil dengan provider sumbernya", async () => {
    stubSearch();
    render(<SearchPanel />);
    fireEvent.change(screen.getByLabelText("Kata kunci pencarian"), {
      target: { value: "laporan" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Cari" }));
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
    expect(screen.getByText(/1 hasil untuk/)).toBeTruthy();
    expect(screen.getByText("local-hdd")).toBeTruthy();
  });

  it("pencarian kosong menampilkan pesan, bukan request ke API", async () => {
    const { calls } = stubSearch();
    render(<SearchPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Cari" }));
    await waitFor(() =>
      expect(screen.getByText("Masukkan kata kunci dulu.")).toBeTruthy(),
    );
    expect(calls.some((c) => c.url.includes("/search?"))).toBe(false);
  });

  it("reindex menampilkan laporan scan (baru/dilihat/hilang)", async () => {
    const { calls } = stubSearch();
    render(<SearchPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Jalankan reindex" }));
    await waitFor(() => expect(screen.getByText("local-hdd")).toBeTruthy());
    expect(
      calls.some(
        (c) => c.url.includes("/search/reindex") && c.init?.method === "POST",
      ),
    ).toBe(true);
    expect(screen.getByText(/Dilihat: 3/)).toBeTruthy();
    expect(screen.getByText(/Baru: 1/)).toBeTruthy();
  });

  it("reindex yang gagal menampilkan error, bukan laporan palsu", async () => {
    stubFetch((url) => {
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      if (url.includes("/search/reindex")) {
        return { status: 503, body: { detail: "provider local-hdd is offline" } };
      }
      return { status: 404, body: { detail: "not found" } };
    });
    render(<SearchPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Jalankan reindex" }));
    await waitFor(() =>
      expect(screen.getByText("provider local-hdd is offline")).toBeTruthy(),
    );
  });
});
