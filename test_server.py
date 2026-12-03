"""Spotify'a bağlanmadan çalışan kontrol: sahte yanıtlarla play_song.  python test_server.py"""

import asyncio

import httpx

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
assert server.play_song("a") == "Çalınıyor: A - B"

fake(httpx.Response(200, json={"tracks": {"items": []}}))
assert "bulunamadı" in server.play_song("yok")

calls = fake(found, httpx.Response(404), httpx.Response(200, json={"devices": [{"id": "d1", "name": "PC"}]}), httpx.Response(204))
assert server.play_song("a").startswith("Çalınıyor")
assert calls[-1][2]["params"] == {"device_id": "d1"}

fake(found, httpx.Response(404), httpx.Response(200, json={"devices": []}))
assert "Açık Spotify cihazı yok" in server.play_song("a")

fake(found, httpx.Response(403, text="PREMIUM_REQUIRED"))
try:
    server.play_song("a")
    raise AssertionError("hata bekleniyordu")
except RuntimeError as e:
    assert "403" in str(e)

tools = asyncio.run(server.mcp.list_tools())
assert len(tools) == 35, len(tools)

# Şarkı "uris", albüm/liste "context_uri" ile çalınır
calls = fake(httpx.Response(204))
server.play_uri("spotify:track:1")
assert calls[0][2]["json"] == {"uris": ["spotify:track:1"]}
calls = fake(httpx.Response(204))
server.play_uri("spotify:playlist:9", position=3)
assert calls[0][2]["json"] == {"context_uri": "spotify:playlist:9", "offset": {"position": 2}}

# Boş güncelleme istek atmaz; false değeri korunur
calls = fake()
server.update_playlist("p")
assert calls == []
calls = fake(httpx.Response(200))
server.update_playlist("p", public=False)
assert calls[0][2]["json"] == {"public": False}

# Taşıma: Spotify'ın insert_before kuralı
for frm, to, before in [(1, 3, 3), (3, 1, 0), (2, 2, 1)]:
    calls = fake(httpx.Response(200, json={}))
    server.move_in_playlist("p", frm, to)
    assert calls[0][2]["json"] == {"range_start": frm - 1, "insert_before": before}

# Sayfalama ve eski/yeni alan adı
page1 = httpx.Response(200, json={"items": [{"item": track}], "next": "x"})
page2 = httpx.Response(200, json={"items": [{"track": track}], "next": None})
calls = fake(page1, page2)
assert [s["position"] for s in server.get_playlist("p")] == [1, 2]
assert calls[1][2]["params"] == {"offset": 1}
print("Tüm kontroller geçti.")
