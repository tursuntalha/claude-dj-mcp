"""Spotify login (Authorization Code + PKCE). No Client Secret is used.

First login:  python auth.py <CLIENT_ID>
"""

import base64
import hashlib
import json
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

# Must match the Redirect URI in the Spotify dashboard exactly
REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPES = (
    "user-read-playback-state user-modify-playback-state "
    "playlist-read-private playlist-read-collaborative "
    "playlist-modify-private playlist-modify-public "
    "user-library-read user-library-modify "
    "user-follow-read user-follow-modify "
    "user-top-read user-read-recently-played "
    "ugc-image-upload"
)
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"

# The token lives outside the repo, in the user's home folder
TOKEN_FILE = Path.home() / ".claude-spotify-mcp" / "token.json"


def _save(client_id: str, data: dict, old_refresh: str | None = None) -> dict:
    token = {
        "client_id": client_id,
        "access_token": data["access_token"],
        # Spotify does not always return a new refresh_token on refresh
        "refresh_token": data.get("refresh_token", old_refresh),
        "expires_at": time.time() + data["expires_in"],
    }
    TOKEN_FILE.parent.mkdir(exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(token), encoding="utf-8")
    return token


def _token_request(form: dict) -> dict:
    response = httpx.post(TOKEN_URL, data=form)
    if response.status_code != 200:
        raise RuntimeError(f"Spotify token error {response.status_code}: {response.text}")
    return response.json()


def access_token() -> str:
    """Returns a valid access token, refreshing it if it has expired."""
    if not TOKEN_FILE.exists():
        raise RuntimeError("Not logged in. Run first: python auth.py <CLIENT_ID>")
    token = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    # 60 s margin so the token does not expire while a request is in flight
    if time.time() > token["expires_at"] - 60:
        data = _token_request({
            "grant_type": "refresh_token",
            "refresh_token": token["refresh_token"],
            "client_id": token["client_id"],
        })
        token = _save(token["client_id"], data, token["refresh_token"])
    return token["access_token"]


def login(client_id: str) -> None:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path != "/callback" or query.get("state") != state:
                self.send_error(404)
                return
            result.update(query)
            message = "Login complete, you can close this tab." if "code" in query else "Login failed."
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(message.encode())

        def log_message(self, *args):
            pass

    url = AUTH_URL + "?" + urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    })

    port = urlparse(REDIRECT_URI).port
    with HTTPServer(("127.0.0.1", port), Callback) as server:
        print("If the browser does not open, go to:\n" + url, flush=True)
        webbrowser.open(url)
        while not result:
            server.handle_request()

    if "code" not in result:
        raise RuntimeError(f"Login was rejected: {result.get('error')}")

    data = _token_request({
        "grant_type": "authorization_code",
        "code": result["code"],
        "redirect_uri": REDIRECT_URI,
        "client_id": client_id,
        "code_verifier": verifier,
    })
    _save(client_id, data)
    print(f"Login successful. Token: {TOKEN_FILE}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python auth.py <CLIENT_ID>")
    login(sys.argv[1])
