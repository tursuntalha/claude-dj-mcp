"""Claude için Spotify MCP sunucusu (stdio)."""

from typing import Literal

import httpx
from mcp.server.mcpserver import MCPServer

from auth import access_token

API = "https://api.spotify.com/v1"

mcp = MCPServer("spotify")


def _request(method: str, path: str, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {access_token()}"}
    return httpx.request(method, API + path, headers=headers, **kwargs)


def _error(response: httpx.Response) -> RuntimeError:
    return RuntimeError(f"Spotify hatası {response.status_code}: {response.text}")


def _call(method: str, path: str, **kwargs) -> httpx.Response:
    response = _request(method, path, **kwargs)
    if not response.is_success:
        raise _error(response)
    return response


def _get(path: str, **params) -> dict:
    return _call("GET", path, params=params).json()


def _pages(path: str) -> list:
    """Sayfalı bir listenin tamamını okur."""
    items = []
    while True:
        page = _get(path, offset=len(items))
        items += page["items"]
        if not page.get("next") or not page["items"]:
            return items


def _name(thing: dict) -> str:
    artists = ", ".join(a["name"] for a in thing.get("artists", []))
    return f"{thing['name']} - {artists}" if artists else thing["name"]


def _brief(thing: dict) -> dict:
    return {"name": _name(thing), "id": thing["id"], "uri": thing["uri"]}


def _search(query: str, kind: str, **params) -> list:
    found = _get("/search", q=query, type=kind, **params)[kind + "s"]["items"]
    return [item for item in found if item]


def _play(body: dict) -> str | None:
    """Çalmayı başlatır. Başlatamazsa kullanıcıya gösterilecek mesajı döndürür."""
    response = _request("PUT", "/me/player/play", json=body)
    if response.status_code == 404:
        # Aktif cihaz yok: tek cihaz açıksa onu kullan, yoksa kullanıcıya bırak
        found = _get("/me/player/devices")["devices"]
        if not found:
            return "Açık Spotify cihazı yok. Telefonda ya da bilgisayarda Spotify'ı aç."
        if len(found) > 1:
            names = ", ".join(d["name"] for d in found)
            return f"Aktif cihaz yok. list_devices ve transfer_playback ile birini seç: {names}"
        response = _request("PUT", "/me/player/play", params={"device_id": found[0]["id"]}, json=body)
    if not response.is_success:
        raise _error(response)
    return None


# --- Arama ve katalog ---

@mcp.tool()
def search(query: str, kind: Literal["track", "album", "artist", "playlist", "show", "episode"] = "track") -> list[dict]:
    """Şarkı, albüm, sanatçı, çalma listesi, podcast (show) veya bölüm (episode) arar."""
    return [_brief(item) for item in _search(query, kind)]


@mcp.tool()
def get_album_tracks(album_id: str) -> list[dict]:
    """Albümdeki şarkıları döndürür."""
    return [_brief(t) for t in _pages(f"/albums/{album_id}/tracks")]


@mcp.tool()
def get_artist_albums(artist_id: str) -> list[dict]:
    """Sanatçının albümlerini döndürür."""
    return [_brief(a) for a in _pages(f"/artists/{artist_id}/albums")]


@mcp.tool()
def get_show_episodes(show_id: str, offset: int = 0) -> list[dict]:
    """Podcast'in bölümlerini yeniden eskiye döndürür. Daha eskiler için offset ver."""
    return [_brief(e) for e in _get(f"/shows/{show_id}/episodes", offset=offset)["items"] if e]


# --- Çalma ---

@mcp.tool()
def play_song(query: str) -> str:
    """Şarkı arar ve ilk sonucu çalar. query: şarkı adı, istenirse sanatçıyla birlikte."""
    items = _search(query, "track", limit=1)
    if not items:
        return f"'{query}' için şarkı bulunamadı."
    return _play({"uris": [items[0]["uri"]]}) or f"Çalınıyor: {_name(items[0])}"


@mcp.tool()
def play_uri(uri: str, position: int | None = None) -> str:
    """Verilen uri'yi çalar: şarkı, bölüm, albüm, çalma listesi veya sanatçı.
    position: albüm ya da listede kaçıncı şarkıdan başlanacağı (1'den başlar)."""
    if uri.split(":")[1] in ("track", "episode"):
        body = {"uris": [uri]}
    else:
        body = {"context_uri": uri}
        if position is not None:
            body["offset"] = {"position": position - 1}
    return _play(body) or "Çalınıyor."


@mcp.tool()
def play_liked_songs() -> str:
    """Beğenilen şarkıların en son eklenen 50 tanesini çalar."""
    # 50: Spotify'ın tek istekte verdiği en yüksek sayı
    uris = [e["track"]["uri"] for e in _get("/me/tracks", limit=50)["items"]]
    if not uris:
        return "Beğenilen şarkı yok."
    return _play({"uris": uris}) or f"Beğenilenlerden {len(uris)} şarkı çalınıyor."


@mcp.tool()
def now_playing() -> dict | str:
    """Şu an çalanı, cihazı, sesi, karışık ve tekrar durumunu döndürür."""
    response = _call("GET", "/me/player")
    if response.status_code == 204:
        return "Aktif cihaz yok."
    state = response.json()
    item = state.get("item")
    return {
        "playing": state["is_playing"],
        "song": _name(item) if item else None,
        "uri": item["uri"] if item else None,
        "progress_seconds": (state.get("progress_ms") or 0) // 1000,
        "device": state["device"]["name"],
        "volume_percent": state["device"].get("volume_percent"),
        "shuffle": state.get("shuffle_state"),
        "repeat": state.get("repeat_state"),
    }


@mcp.tool()
def pause() -> str:
    """Çalmayı durdurur."""
    _call("PUT", "/me/player/pause")
    return "Durduruldu."


@mcp.tool()
def resume() -> str:
    """Kaldığı yerden devam ettirir."""
    return _play({}) or "Devam ediyor."


@mcp.tool()
def next_track() -> str:
    """Sonraki şarkıya geçer."""
    _call("POST", "/me/player/next")
    return "Sonraki şarkıya geçildi."


@mcp.tool()
def previous_track() -> str:
    """Önceki şarkıya döner."""
    _call("POST", "/me/player/previous")
    return "Önceki şarkıya dönüldü."


@mcp.tool()
def seek(seconds: int) -> str:
    """Şarkıda verilen saniyeye atlar."""
    _call("PUT", "/me/player/seek", params={"position_ms": seconds * 1000})
    return f"{seconds}. saniyeye atlandı."


@mcp.tool()
def set_volume(percent: int) -> str:
    """Ses seviyesini ayarlar (0-100)."""
    _call("PUT", "/me/player/volume", params={"volume_percent": percent})
    return f"Ses %{percent}."


@mcp.tool()
def set_shuffle(on: bool) -> str:
    """Karışık çalmayı açar veya kapatır."""
    _call("PUT", "/me/player/shuffle", params={"state": "true" if on else "false"})
    return "Karışık çalma açık." if on else "Karışık çalma kapalı."


@mcp.tool()
def set_repeat(mode: Literal["off", "track", "context"]) -> str:
    """Tekrar modu: off (kapalı), track (şarkı), context (liste/albüm)."""
    _call("PUT", "/me/player/repeat", params={"state": mode})
    return f"Tekrar modu: {mode}."


@mcp.tool()
def get_queue() -> list[str]:
    """Sıradaki şarkıları döndürür."""
    return [_name(t) for t in _get("/me/player/queue")["queue"]]


@mcp.tool()
def add_to_queue(uri: str) -> str:
    """Şarkıyı veya bölümü sıraya ekler."""
    _call("POST", "/me/player/queue", params={"uri": uri})
    return "Sıraya eklendi."


@mcp.tool()
def list_devices() -> list[dict]:
    """Açık Spotify cihazlarını döndürür."""
    return [{"id": d["id"], "name": d["name"], "type": d["type"], "active": d["is_active"]}
            for d in _get("/me/player/devices")["devices"]]


@mcp.tool()
def transfer_playback(device_id: str, start_playing: bool = True) -> str:
    """Çalmayı başka bir cihaza aktarır."""
    _call("PUT", "/me/player", json={"device_ids": [device_id], "play": start_playing})
    return "Cihaz değiştirildi."


# --- Çalma listeleri ---

@mcp.tool()
def list_playlists() -> list[dict]:
    """Kullanıcının çalma listelerini döndürür."""
    return [{**_brief(p), "owner": p["owner"].get("display_name")}
            for p in _pages("/me/playlists") if p]


@mcp.tool()
def get_playlist(playlist_id: str) -> list[dict]:
    """Listedeki şarkıları sırasıyla döndürür (position 1'den başlar).
    Yalnızca kullanıcının sahip veya ortak olduğu listelerde çalışır."""
    songs = []
    for position, entry in enumerate(_pages(f"/playlists/{playlist_id}/items"), start=1):
        item = entry.get("item") or entry.get("track")
        if item:
            songs.append({"position": position, "name": _name(item), "uri": item["uri"]})
    return songs


@mcp.tool()
def create_playlist(name: str, description: str = "") -> dict:
    """Yeni bir çalma listesi oluşturur."""
    body = {"name": name, "description": description, "public": False}
    return _brief(_call("POST", "/me/playlists", json=body).json())


@mcp.tool()
def add_to_playlist(playlist_id: str, uris: list[str]) -> str:
    """Şarkıları listenin sonuna ekler (tek seferde en fazla 100)."""
    _call("POST", f"/playlists/{playlist_id}/items", json={"uris": uris})
    return f"{len(uris)} şarkı eklendi."


@mcp.tool()
def remove_from_playlist(playlist_id: str, uris: list[str]) -> str:
    """Şarkıları listeden çıkarır. Aynı şarkı listede birden çok kez varsa hepsi çıkar.
    Çağırmadan önce kullanıcıya hangi şarkıların çıkacağını söyle."""
    _call("DELETE", f"/playlists/{playlist_id}/items", json={"items": [{"uri": u} for u in uris]})
    return f"{len(uris)} şarkı listeden çıkarıldı."


@mcp.tool()
def move_in_playlist(playlist_id: str, from_position: int, to_position: int) -> str:
    """Bir şarkıyı from_position'dan to_position'a taşır (1'den başlar)."""
    start, target = from_position - 1, to_position - 1
    # Spotify 'insert_before'u taşımadan önceki sıraya göre sayar
    insert_before = target + 1 if target > start else target
    _call("PUT", f"/playlists/{playlist_id}/items",
          json={"range_start": start, "insert_before": insert_before})
    return f"{from_position}. sıradaki şarkı {to_position}. sıraya taşındı."


@mcp.tool()
def update_playlist(playlist_id: str, name: str | None = None,
                    description: str | None = None, public: bool | None = None) -> str:
    """Listenin adını, açıklamasını veya herkese açıklığını değiştirir."""
    changes = {"name": name, "description": description, "public": public}
    body = {key: value for key, value in changes.items() if value is not None}
    if not body:
        return "Değiştirilecek bir şey verilmedi."
    _call("PUT", f"/playlists/{playlist_id}", json=body)
    return "Liste güncellendi."


@mcp.tool()
def delete_playlist(playlist_id: str) -> str:
    """Listeyi kullanıcının kitaplığından siler (takibi bırakır).
    Çağırmadan önce kullanıcıdan liste adıyla açık onay al."""
    _call("DELETE", "/me/library", params={"uris": f"spotify:playlist:{playlist_id}"})
    return "Liste silindi."


# --- Kitaplık ve dinleme geçmişi ---

@mcp.tool()
def get_library(kind: Literal["tracks", "albums", "shows", "episodes"] = "tracks", offset: int = 0) -> dict:
    """Beğenilen şarkıları, kayıtlı albüm, podcast veya bölümleri döndürür.
    total toplam sayıdır; devamı için offset ver."""
    page = _get(f"/me/{kind}", offset=offset)
    return {"total": page["total"], "items": [_brief(e[kind[:-1]]) for e in page["items"]]}


@mcp.tool()
def save_to_library(uris: list[str]) -> str:
    """Beğenir, kaydeder veya takip eder: şarkı, albüm, bölüm, podcast, sanatçı (en fazla 40)."""
    _call("PUT", "/me/library", params={"uris": ",".join(uris)})
    return f"{len(uris)} öğe kitaplığa eklendi."


@mcp.tool()
def remove_from_library(uris: list[str]) -> str:
    """Beğeniyi veya takibi kaldırır (en fazla 40). Çağırmadan önce kullanıcıya neyin kalkacağını söyle."""
    _call("DELETE", "/me/library", params={"uris": ",".join(uris)})
    return f"{len(uris)} öğe kitaplıktan çıkarıldı."


@mcp.tool()
def check_library(uris: list[str]) -> dict[str, bool]:
    """Verilen uri'lerin kitaplıkta olup olmadığını döndürür."""
    return dict(zip(uris, _get("/me/library/contains", uris=",".join(uris))))


@mcp.tool()
def followed_artists() -> list[dict]:
    """Takip edilen sanatçıları döndürür."""
    artists, params = [], {"type": "artist"}
    while True:
        page = _get("/me/following", **params)["artists"]
        artists += [_brief(a) for a in page["items"]]
        after = (page.get("cursors") or {}).get("after")
        if not after:
            return artists
        params["after"] = after


@mcp.tool()
def top_items(kind: Literal["tracks", "artists"] = "tracks",
              time_range: Literal["short_term", "medium_term", "long_term"] = "medium_term") -> list[dict]:
    """En çok dinlenen şarkı veya sanatçılar. short_term ~4 hafta, medium_term ~6 ay,
    long_term ~1 yıl ve üzeri. Öneri yaparken bunu kullan, sonra search ile bul."""
    return [_brief(i) for i in _get(f"/me/top/{kind}", time_range=time_range)["items"]]


@mcp.tool()
def recently_played() -> list[dict]:
    """Son dinlenen şarkılar."""
    return [{**_brief(e["track"]), "played_at": e["played_at"]}
            for e in _get("/me/player/recently-played")["items"]]


if __name__ == "__main__":
    mcp.run()
