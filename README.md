# Claude DJ MCP

[Türkçe](README.tr.md)

A local [MCP](https://modelcontextprotocol.io) server that lets Claude control your Spotify account: playback, playlists, library and listening history.

This is an unofficial project, not affiliated with or endorsed by Spotify.

> Tool descriptions and result messages are currently in Turkish. Claude understands them and replies in your language.

## Tools (35)

- **Search and catalog:** `search`, `get_album_tracks`, `get_artist_albums`, `get_show_episodes`
- **Playback:** `play_song`, `play_uri`, `play_liked_songs`, `now_playing`, `pause`, `resume`, `next_track`, `previous_track`, `seek`, `set_volume`, `set_shuffle`, `set_repeat`, `get_queue`, `add_to_queue`, `list_devices`, `transfer_playback`
- **Playlists:** `list_playlists`, `get_playlist`, `create_playlist`, `add_to_playlist`, `remove_from_playlist`, `move_in_playlist`, `update_playlist`, `delete_playlist`
- **Library and history:** `get_library`, `save_to_library`, `remove_from_library`, `check_library`, `followed_artists`, `top_items`, `recently_played`

Example requests: "shuffle my liked songs", "make a playlist of 10 songs similar to what I played recently", "move playback to my phone".

## Requirements

- Spotify **Premium**
- Python (tested with 3.12)

## Setup

1. Go to the [Spotify developer dashboard](https://developer.spotify.com/dashboard) and choose **Create app**. Set the Redirect URI to `http://127.0.0.1:8888/callback`, select **Web API**, and copy the Client ID.
2. Clone and install:
   ```
   git clone https://github.com/tursuntalha/claude-dj-mcp.git
   cd claude-dj-mcp
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
3. Log in (opens your browser):
   ```
   .venv\Scripts\python auth.py <CLIENT_ID>
   ```
4. Add it to Claude Code, using full paths:
   ```
   claude mcp add spotify -- <project>\.venv\Scripts\python.exe <project>\server.py
   ```

On macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python`.

Everyone uses their own Spotify app and Client ID. No Client Secret is needed (PKCE). The token is stored in `~/.claude-spotify-mcp/token.json`; do not share that file.

## Limitations

- Spotify's recommendations and audio features endpoints are closed to new apps, so Claude makes recommendations from your listening history.
- Playlist contents can only be read for playlists you own or collaborate on.

## Status

Search, catalog, library, history and playlist editing have been tried against a real account. Playing a single song works. The other playback controls (pause, skip, volume, shuffle, repeat, seek, queue, device transfer, playing albums or playlists) have not been verified on a real account yet.

## Tests

Offline checks with fake responses, no Spotify account needed:

```
.venv\Scripts\python test_server.py
```
