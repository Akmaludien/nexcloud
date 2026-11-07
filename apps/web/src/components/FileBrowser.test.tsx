import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FileBrowser from "./FileBrowser";
import {
  FILE_A,
  FILE_OFFLINE,
  FOLDER_DOCS,
  PROVIDER_VIEW,
  stubFetch,
} from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const FILES_LIST = {
  items: [FILE_A],
  folders: [FOLDER_DOCS],
  total: 1,
  limit: 50,
  offset: 0,
  provider_id: null,
  folder_id: null,
  providers: [
    {
      provider_id: "local-hdd",
      status: "online",
      last_health_check: "2026-11-06T10:00:00Z",
      last_seen_online: "2026-11-06T10:00:00Z",
      last_successful_scan: "2026-11-06T09:00:00Z",
      files_total: 1,
      files_fresh: 1,
      files_stale: 0,
      files_available: 1,
      files_offline: 0,
      files_missing: 0,
    },
  ],
};

function stubFileBrowser() {
  return stubFetch((url, init) => {
    if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
    if (url.includes("/files/upload")) return { status: 201, body: FILE_A };
    if (url.includes("/files/folders")) return { status: 201, body: FOLDER_DOCS };
    if (url.includes("/files/") && url.includes("/rename")) return { body: FILE_A };
    if (url.includes("/files/") && init?.method === "DELETE") {
      return { body: { id: "file-a", deleted: true, deleted_at: "2026-11-06T11:00:00Z" } };
    }
    if (url.includes("/files/") && url.includes("/download")) {
      return { body: {} };
    }
    if (url.includes("/files")) return { body: FILES_LIST };
    return { status: 404, body: { detail: "not found" } };
  });
}

describe("FileBrowser", () => {
  it("menampilkan folder + file dengan badge freshness/availability", async () => {
    stubFileBrowser();
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
    expect(screen.getByText("docs")).toBeTruthy();
    expect(screen.getByText("Tersedia")).toBeTruthy();
    expect(screen.getByText("Segar")).toBeTruthy();
  });

  it("klik folder memuat isi folder (folder_id) dan breadcrumb muncul", async () => {
    const { calls } = stubFileBrowser();
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("docs")).toBeTruthy());
    fireEvent.click(screen.getByText("docs"));
    await waitFor(() =>
      expect(
        calls.some((c) => c.url.includes("folder_id=folder-docs")),
      ).toBe(true),
    );
    expect(screen.getAllByText("docs").length).toBeGreaterThan(0);
  });

  it("hapus butuh konfirmasi: klik Hapus saja belum menghapus", async () => {
    const { calls } = stubFileBrowser();
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
    const aksiBtn = screen.getByRole("button", { name: /Aksi/ });
    fireEvent.click(aksiBtn);
    const hapusBtn = await screen.findByRole("button", { name: "Hapus" });
    fireEvent.click(hapusBtn);
    await waitFor(() =>
      expect(screen.getByText(/Hapus laporan.txt\?/)).toBeTruthy(),
    );
    expect(
      calls.some((c) => (c.init?.method ?? "GET") === "DELETE"),
    ).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Ya, hapus" }));
    await waitFor(() =>
      expect(
        calls.some(
          (c) =>
            c.init?.method === "DELETE" && c.url.includes("confirm=true"),
        ),
      ).toBe(true),
    );
    await waitFor(() => expect(screen.getByText(/dihapus/)).toBeTruthy());
  });

  it("upload mengirim multipart ke /files/upload dan menampilkan hasil", async () => {
    const { calls } = stubFileBrowser();
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Upload file" }));
    const input = screen.getByLabelText("File") as HTMLInputElement;
    const file = new File(["hello"], "catatan.txt", { type: "text/plain" });
    // `files` read-only di jsdom: set lewat defineProperty
    Object.defineProperty(input, "files", {
      value: [file],
      configurable: true,
    });
    fireEvent.change(screen.getByLabelText(/Path tujuan/), {
      target: { value: "catatan.txt" },
    });
    const submitBtn = screen.getByRole("button", { name: "Upload" });
    fireEvent.submit(submitBtn.closest("form")!);
    await waitFor(() =>
      expect(
        calls.some(
          (c) => c.url.includes("/files/upload") && c.init?.method === "POST",
        ),
      ).toBe(true),
    );
    await waitFor(() => expect(screen.getByText(/Upload berhasil/)).toBeTruthy());
  });

  it("tombol Download dinonaktifkan untuk file offline (cache, bukan file)", async () => {
    stubFetch((url) => {
      if (url.includes("/providers")) return { body: { providers: [PROVIDER_VIEW] } };
      if (url.includes("/files")) {
        return {
          body: {
            ...FILES_LIST,
            items: [FILE_OFFLINE],
            providers: [
              {
                ...FILES_LIST.providers[0],
                status: "offline",
                files_offline: 1,
                files_available: 0,
              },
            ],
          },
        };
      }
      return { status: 404, body: { detail: "not found" } };
    });
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("lama.txt")).toBeTruthy());
    expect(screen.getByText("Offline (cache)")).toBeTruthy();
    const downloadBtn = screen.getByRole("button", {
      name: "Download",
    }) as HTMLButtonElement;
    expect(downloadBtn.disabled).toBe(true);
    expect(
      screen.getByText(/Ada provider offline: metadata di bawah ini adalah cache/),
    ).toBeTruthy();
  });

  it("rename: form muncul, submit memanggil POST rename", async () => {
    const { calls } = stubFileBrowser();
    render(<FileBrowser />);
    await waitFor(() => expect(screen.getByText("laporan.txt")).toBeTruthy());
    const aksiBtn = screen.getByRole("button", { name: /Aksi/ });
    fireEvent.click(aksiBtn);
    const renameBtn = await screen.findByRole("button", { name: "Rename" });
    fireEvent.click(renameBtn);
    const input = screen.getByLabelText("Nama baru");
    fireEvent.change(input, { target: { value: "laporan-baru.txt" } });
    fireEvent.click(screen.getByRole("button", { name: "Simpan" }));
    await waitFor(() =>
      expect(
        calls.some(
          (c) =>
            c.url.includes("/files/file-a/rename") && c.init?.method === "POST",
        ),
      ).toBe(true),
    );
  });
});
