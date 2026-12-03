# Claude DJ MCP

[English](README.md)

Spotify'ı Claude'dan yönet: çalma, çalma listeleri, kitaplık ve dinleme geçmişi (36 araç). Resmi bir Spotify ürünü değildir. **Spotify Premium** ve Python gerekir (3.12 ile denendi).

## Kurulum

1. [Spotify uygulaması oluştur](https://developer.spotify.com/dashboard): Redirect URI `http://127.0.0.1:8888/callback`, API **Web API**. Client ID'yi kopyala.
2. Kur ve giriş yap:
   ```
   git clone https://github.com/tursuntalha/claude-dj-mcp.git
   cd claude-dj-mcp
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python auth.py <CLIENT_ID>
   ```
3. Claude Code'a ekle (tam yolları yaz):
   ```
   claude mcp add spotify -- <proje>\.venv\Scripts\python.exe <proje>\server.py
   ```

macOS/Linux'ta `.venv/bin/python` kullan. Token `~/.claude-spotify-mcp/` içinde durur, paylaşma.

## Lisans

[MIT](LICENSE)
