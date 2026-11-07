import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LoginPage from "./LoginPage";
import { stubFetch } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
});

function fillPassword(value: string) {
  fireEvent.change(screen.getByLabelText("Password"), {
    target: { value },
  });
}

describe("LoginPage: Phase 8", () => {
  it("login sukses memanggil onSuccess", async () => {
    const { calls } = stubFetch((url) => {
      if (url.includes("/auth/login")) {
        return { body: { authenticated: true, expires_at: "2026-11-13T00:00:00Z" } };
      }
      return { status: 404, body: { detail: "not found" } };
    });
    const onSuccess = vi.fn();
    render(<LoginPage setupRequired={false} onSuccess={onSuccess} />);
    fillPassword("password-benar-123");
    fireEvent.click(screen.getByRole("button", { name: "Masuk" }));
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
    expect(calls.some((c) => c.url.includes("/auth/login"))).toBe(true);
  });

  it("login gagal menampilkan pesan error backend", async () => {
    stubFetch((url) => {
      if (url.includes("/auth/login")) {
        return { status: 401, body: { detail: "password salah" } };
      }
      return { status: 404, body: { detail: "not found" } };
    });
    const onSuccess = vi.fn();
    render(<LoginPage setupRequired={false} onSuccess={onSuccess} />);
    fillPassword("password-salah");
    fireEvent.click(screen.getByRole("button", { name: "Masuk" }));
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain("password salah"),
    );
    expect(onSuccess).not.toHaveBeenCalled();
  });

  it("mode setup: password pendek dan konfirmasi beda ditolak di client", async () => {
    stubFetch(() => ({ status: 404, body: { detail: "not found" } }));
    render(<LoginPage setupRequired={true} onSuccess={vi.fn()} />);
    fillPassword("pendek");
    fireEvent.click(screen.getByRole("button", { name: "Simpan password" }));
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain(
        "minimal 12 karakter",
      ),
    );
    fillPassword("password-panjang-123");
    fireEvent.change(screen.getByLabelText("Konfirmasi password"), {
      target: { value: "password-lain-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Simpan password" }));
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain("tidak cocok"),
    );
  });

  it("mode setup sukses lalu beralih ke layar login", async () => {
    stubFetch((url) => {
      if (url.includes("/auth/setup")) return { body: { setup: true } };
      return { status: 404, body: { detail: "not found" } };
    });
    render(<LoginPage setupRequired={true} onSuccess={vi.fn()} />);
    fillPassword("password-panjang-123");
    fireEvent.change(screen.getByLabelText("Konfirmasi password"), {
      target: { value: "password-panjang-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Simpan password" }));
    await waitFor(() =>
      expect(screen.getByText("Masuk ke NexCloud")).toBeTruthy(),
    );
  });
});
