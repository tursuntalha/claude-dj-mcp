# Claude DJ MCP

[Türkçe](README.tr.md)

Control Spotify from Claude: playback, playlists, library and listening history (36 tools). Unofficial, not affiliated with Spotify. Requires **Spotify Premium** and Python (tested with 3.12).

## Setup

1. [Create a Spotify app](https://developer.spotify.com/dashboard): Redirect URI `http://127.0.0.1:8888/callback`, API **Web API**. Copy the Client ID.
2. Install and log in:
   ```
   git clone https://github.com/tursuntalha/claude-dj-mcp.git
   cd claude-dj-mcp
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python auth.py <CLIENT_ID>
   ```
3. Add to Claude Code (use full paths):
   ```
   claude mcp add spotify -- <project>\.venv\Scripts\python.exe <project>\server.py
   ```

On macOS/Linux use `.venv/bin/python`. Your token stays in `~/.claude-spotify-mcp/`; do not share it.

## License

[MIT](LICENSE)
