"""Helper script untuk mendapatkan Refresh Token Google Drive OAuth 2.0.

Skrip ini menjalankan server lokal sementara untuk menangkap kode otorisasi
Google OAuth secara otomatis tanpa perlu copy-paste token manual yang rumit.

Cara penggunaan:
    .\\apps\\api\\.venv\\Scripts\\python.exe scripts\\get_gdrive_token.py
"""

from __future__ import annotations

import http.server
import json
import socketserver
import sys
import urllib.parse
import urllib.request
import webbrowser

PORT = 8085
REDIRECT_URI = f"http://127.0.0.1:{PORT}"
AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/drive"


class OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    auth_code: str | None = None

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        if "code" in params:
            OAuthCallbackHandler.auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            html_success = """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Otorisasi Berhasil</title>
                <style>
                    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #111113; color: #f4f4f5; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                    .card { background: #1a1a1e; border: 1px solid #27272a; padding: 2rem; border-radius: 12px; text-align: center; max-width: 420px; }
                    h2 { color: #f59e0b; margin-top: 0; }
                    p { color: #a1a1aa; font-size: 14px; line-height: 1.5; }
                </style>
            </head>
            <body>
                <div class="card">
                    <h2>Otorisasi Berhasil!</h2>
                    <p>Izin Google Drive berhasil diterima oleh NexCloud. Anda dapat menutup tab browser ini dan kembali ke terminal Anda.</p>
                </div>
            </body>
            </html>
            """
            self.wfile.write(html_success.encode("utf-8"))
        else:
            self.send_response(400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Gagal mendapatkan kode otorisasi dari Google.")

    def log_message(self, format: str, *args) -> None:
        # Menghindari logging bising di terminal
        pass


def exchange_code_for_tokens(
    client_id: str, client_secret: str, code: str
) -> dict:
    data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        TOKEN_ENDPOINT,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    print("=" * 60)
    print("NexCloud Personal: Google Drive OAuth Helper")
    print("=" * 60)
    print()
    print("Langkah persiapan (jika belum punya):")
    print("1. Buka https://console.cloud.google.com/")
    print("2. Aktifkan 'Google Drive API' di menu APIs & Services > Library.")
    print("3. Di Credentials, buat 'OAuth 2.0 Client ID' bertipe 'Desktop app'.")
    print("4. Pastikan email Anda sudah ditambahkan di OAuth Consent Screen > Test Users.")
    print()

    client_id = input("Masukkan OAuth Client ID: ").strip()
    if not client_id:
        print("Error: Client ID tidak boleh kosong.")
        sys.exit(1)

    client_secret = input("Masukkan OAuth Client Secret: ").strip()
    if not client_secret:
        print("Error: Client Secret tidak boleh kosong.")
        sys.exit(1)

    auth_params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    auth_url = f"{AUTH_ENDPOINT}?{auth_params}"

    print("\nMembuka browser untuk otorisasi akun Google...")
    print(f"Jika browser tidak terbuka otomatis, silakan buka URL berikut:\n{auth_url}\n")
    webbrowser.open(auth_url)

    print(f"Menunggu otorisasi dari browser di http://127.0.0.1:{PORT}...")
    server = socketserver.TCPServer(("127.0.0.1", PORT), OAuthCallbackHandler)

    while OAuthCallbackHandler.auth_code is None:
        server.handle_request()

    server.server_close()
    code = OAuthCallbackHandler.auth_code
    print("Kode otorisasi berhasil diterima! Menghubungi Google untuk menukar token...")

    try:
        tokens = exchange_code_for_tokens(client_id, client_secret, code)
    except Exception as exc:
        print(f"\nError saat menukar token dengan Google: {exc}")
        sys.exit(1)

    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        print("\nPeringatan: Google tidak mengembalikan refresh_token baru.")
        print("Hal ini terjadi jika izin sudah pernah diberikan sebelumnya.")
        print("Buka https://myaccount.google.com/connections, cabut akses aplikasi,")
        print("lalu jalankan ulang skrip ini agar Google menerbitkan refresh_token baru.")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("BERHASIL MENDAPATKAN TOKEN GOOGLE DRIVE!")
    print("=" * 60)
    print("\nSalin nilai di bawah ini ke form '+ Tambah Akun Cloud' di NexCloud UI:")
    print("-" * 60)
    print(f"OAuth Client ID     : {client_id}")
    print(f"OAuth Client Secret : {client_secret}")
    print(f"Refresh Token       : {refresh_token}")
    print("-" * 60)
    print("\nAnda sekarang dapat memasukkannya di tab 'Google Drive' pada http://localhost:5173\n")


if __name__ == "__main__":
    main()
