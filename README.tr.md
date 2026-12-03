# Claude için Spotify MCP
n[English](README.md)

Claude'dan Spotify'ı yönetmeni sağlayan yerel MCP sunucusu. Resmi bir Spotify ürünü değildir.

## Araçlar
- **Arama ve katalog:** `search`, `get_album_tracks`, `get_artist_albums`, `get_show_episodes`
- **Çalma:** `play_song`, `play_uri`, `play_liked_songs`, `now_playing`, `pause`, `resume`, `next_track`, `previous_track`, `seek`, `set_volume`, `set_shuffle`, `set_repeat`, `get_queue`, `add_to_queue`, `list_devices`, `transfer_playback`
- **Çalma listeleri:** `list_playlists`, `get_playlist`, `create_playlist`, `add_to_playlist`, `remove_from_playlist`, `move_in_playlist`, `update_playlist`, `delete_playlist`
- **Kitaplık ve geçmiş:** `get_library`, `save_to_library`, `remove_from_library`, `check_library`, `followed_artists`, `top_items`, `recently_played`

Örnek istekler: "karışık modda beğendiklerimi çal", "son dinlediklerime benzer 10 şarkıyla liste yap", "çalmayı telefona aktar".

## Sınırlar
- Spotify'ın öneri motoru ve ses özellikleri yeni uygulamalara kapalı; öneriyi Claude dinleme geçmişine bakarak yapar.
- Çalma listesi içeriği yalnızca sahip veya ortak olduğun listelerde okunur.

## Gerekenler
- Spotify **Premium**
- Python (3.12 ile denendi)

## Kurulum

1. [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) → **Create app**. Redirect URI: `http://127.0.0.1:8888/callback`, API: **Web API**. Client ID'yi kopyala.
2. Bağımlılıklar:
   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
3. Giriş (tarayıcı açılır):
   ```
   .venv\Scripts\python auth.py <CLIENT_ID>
   ```
4. Claude Code'a ekle (tam yolları yaz):
   ```
   claude mcp add spotify -- <proje>\.venv\Scripts\python.exe <proje>\server.py
   ```

macOS/Linux'ta `.venv\Scripts\python` yerine `.venv/bin/python` kullan.

Token `~/.claude-spotify-mcp/token.json` içinde durur; bu dosyayı paylaşma. Client Secret gerekmez.

## Lisans

[MIT](LICENSE)
