"""Offline checks with fake responses, no Spotify account needed.  python test_server.py"""

import asyncio
import base64
import tempfile
from pathlib import Path

import httpx
from PIL import Image

import server


def fake(*responses):
    queue, calls = list(responses), []

    def request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        return queue.pop(0)

    server._request = request
    return calls


track = {"name": "A", "uri": "spotify:track:1", "artists": [{"name": "B"}]}
track["id"] = "1"
found = httpx.Response(200, json={"tracks": {"items": [track]}})

fake(found, httpx.Response(204))
assert server.play_song("a") == "Playing: A - B"

fake(httpx.Response(200, json={"tracks": {"items": []}}))
assert "No song found" in server.play_song("nothing")

calls = fake(found, httpx.Response(404), httpx.Response(200, json={"devices": [{"id": "d1", "name": "PC"}]}), httpx.Response(204))
assert server.play_song("a").startswith("Playing")
assert calls[-1][2]["params"] == {"device_id": "d1"}

fake(found, httpx.Response(404), httpx.Response(200, json={"devices": []}))
assert "No Spotify device is open" in server.play_song("a")

fake(found, httpx.Response(403, text="PREMIUM_REQUIRED"))
try:
    server.play_song("a")
    raise AssertionError("expected an error")
except RuntimeError as e:
    assert "403" in str(e)

tools = asyncio.run(server.mcp.list_tools())
assert len(tools) == 36, len(tools)

# A large PNG becomes a JPEG under Spotify's limit
with tempfile.TemporaryDirectory() as folder:
    png = Path(folder) / "big.png"
    Image.effect_noise((2000, 2000), 100).save(png)
    calls = fake(httpx.Response(202))
    server.set_playlist_cover("p", str(png))
    sent = calls[0][2]["content"]
    assert len(sent) <= server.COVER_LIMIT
    assert base64.b64decode(sent).startswith(bytes([0xFF, 0xD8]))

# Tracks play via "uris", albums and playlists via "context_uri"
calls = fake(httpx.Response(204))
server.play_uri("spotify:track:1")
assert calls[0][2]["json"] == {"uris": ["spotify:track:1"]}
calls = fake(httpx.Response(204))
server.play_uri("spotify:playlist:9", position=3)
assert calls[0][2]["json"] == {"context_uri": "spotify:playlist:9", "offset": {"position": 2}}

# An empty update sends nothing; a False value is kept
calls = fake()
server.update_playlist("p")
assert calls == []
calls = fake(httpx.Response(200))
server.update_playlist("p", public=False)
assert calls[0][2]["json"] == {"public": False}

# Moving: Spotify's insert_before rule
for frm, to, before in [(1, 3, 3), (3, 1, 0), (2, 2, 1)]:
    calls = fake(httpx.Response(200, json={}))
    server.move_in_playlist("p", frm, to)
    assert calls[0][2]["json"] == {"range_start": frm - 1, "insert_before": before}

# Pagination, and both the old and new field names
page1 = httpx.Response(200, json={"items": [{"item": track}], "next": "x"})
page2 = httpx.Response(200, json={"items": [{"track": track}], "next": None})
calls = fake(page1, page2)
assert [s["position"] for s in server.get_playlist("p")] == [1, 2]
assert calls[1][2]["params"] == {"offset": 1}
print("All checks passed.")
