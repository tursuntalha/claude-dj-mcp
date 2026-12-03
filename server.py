"""Spotify MCP server for Claude (stdio)."""

import base64
import io
from pathlib import Path
from typing import Literal

import httpx
from mcp.server.mcpserver import MCPServer
from PIL import Image, ImageOps

from auth import access_token

API = "https://api.spotify.com/v1"

mcp = MCPServer("spotify")


def _request(method: str, path: str, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {access_token()}", **kwargs.pop("headers", {})}
    return httpx.request(method, API + path, headers=headers, **kwargs)


def _error(response: httpx.Response) -> RuntimeError:
    return RuntimeError(f"Spotify error {response.status_code}: {response.text}")


def _call(method: str, path: str, **kwargs) -> httpx.Response:
    response = _request(method, path, **kwargs)
    if not response.is_success:
        raise _error(response)
    return response


def _get(path: str, **params) -> dict:
    return _call("GET", path, params=params).json()


def _pages(path: str) -> list:
    """Reads every page of a paginated list."""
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
    """Starts playback. If it cannot, returns a message for the user."""
    response = _request("PUT", "/me/player/play", json=body)
    if response.status_code == 404:
        # No active device: use the only open one, otherwise leave the choice to the user
        found = _get("/me/player/devices")["devices"]
        if not found:
            return "No Spotify device is open. Open Spotify on your phone or computer."
        if len(found) > 1:
            names = ", ".join(d["name"] for d in found)
            return f"No active device. Pick one with list_devices and transfer_playback: {names}"
        response = _request("PUT", "/me/player/play", params={"device_id": found[0]["id"]}, json=body)
    if not response.is_success:
        raise _error(response)
    return None


# --- Search and catalog ---

@mcp.tool()
def search(query: str, kind: Literal["track", "album", "artist", "playlist", "show", "episode"] = "track") -> list[dict]:
    """Search for a track, album, artist, playlist, podcast (show) or episode."""
    return [_brief(item) for item in _search(query, kind)]


@mcp.tool()
def get_album_tracks(album_id: str) -> list[dict]:
    """List the tracks of an album."""
    return [_brief(t) for t in _pages(f"/albums/{album_id}/tracks")]


@mcp.tool()
def get_artist_albums(artist_id: str) -> list[dict]:
    """List an artist's albums."""
    return [_brief(a) for a in _pages(f"/artists/{artist_id}/albums")]


@mcp.tool()
def get_show_episodes(show_id: str, offset: int = 0) -> list[dict]:
    """List a podcast's episodes, newest first. Pass offset for older ones."""
    return [_brief(e) for e in _get(f"/shows/{show_id}/episodes", offset=offset)["items"] if e]


# --- Playback ---

@mcp.tool()
def play_song(query: str) -> str:
    """Search for a song and play the first result. query: song title, optionally with the artist."""
    items = _search(query, "track", limit=1)
    if not items:
        return f"No song found for '{query}'."
    return _play({"uris": [items[0]["uri"]]}) or f"Playing: {_name(items[0])}"


@mcp.tool()
def play_uri(uri: str, position: int | None = None) -> str:
    """Play a uri: track, episode, album, playlist or artist.
    position: which track of the album or playlist to start from (1-based)."""
    if uri.split(":")[1] in ("track", "episode"):
        body = {"uris": [uri]}
    else:
        body = {"context_uri": uri}
        if position is not None:
            body["offset"] = {"position": position - 1}
    return _play(body) or "Playing."


@mcp.tool()
def play_liked_songs() -> str:
    """Play the 50 most recently liked songs."""
    # 50: the most Spotify returns in one request
    uris = [e["track"]["uri"] for e in _get("/me/tracks", limit=50)["items"]]
    if not uris:
        return "There are no liked songs."
    return _play({"uris": uris}) or f"Playing {len(uris)} liked songs."


@mcp.tool()
def now_playing() -> dict | str:
    """Get the current song, device, volume, shuffle and repeat state."""
    response = _call("GET", "/me/player")
    if response.status_code == 204:
        return "No active device."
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
    """Pause playback."""
    _call("PUT", "/me/player/pause")
    return "Paused."


@mcp.tool()
def resume() -> str:
    """Resume playback."""
    return _play({}) or "Resumed."


@mcp.tool()
def next_track() -> str:
    """Skip to the next track."""
    _call("POST", "/me/player/next")
    return "Skipped to the next track."


@mcp.tool()
def previous_track() -> str:
    """Go back to the previous track."""
    _call("POST", "/me/player/previous")
    return "Went back to the previous track."


@mcp.tool()
def seek(seconds: int) -> str:
    """Jump to a position in the current track, in seconds."""
    _call("PUT", "/me/player/seek", params={"position_ms": seconds * 1000})
    return f"Jumped to second {seconds}."


@mcp.tool()
def set_volume(percent: int) -> str:
    """Set the volume (0-100)."""
    _call("PUT", "/me/player/volume", params={"volume_percent": percent})
    return f"Volume set to {percent}%."


@mcp.tool()
def set_shuffle(on: bool) -> str:
    """Turn shuffle on or off."""
    _call("PUT", "/me/player/shuffle", params={"state": "true" if on else "false"})
    return "Shuffle on." if on else "Shuffle off."


@mcp.tool()
def set_repeat(mode: Literal["off", "track", "context"]) -> str:
    """Set the repeat mode: off, track, or context (playlist/album)."""
    _call("PUT", "/me/player/repeat", params={"state": mode})
    return f"Repeat mode: {mode}."


@mcp.tool()
def get_queue() -> list[str]:
    """List the songs in the queue."""
    return [_name(t) for t in _get("/me/player/queue")["queue"]]


@mcp.tool()
def add_to_queue(uri: str) -> str:
    """Add a track or episode to the queue."""
    _call("POST", "/me/player/queue", params={"uri": uri})
    return "Added to the queue."


@mcp.tool()
def list_devices() -> list[dict]:
    """List open Spotify devices."""
    return [{"id": d["id"], "name": d["name"], "type": d["type"], "active": d["is_active"]}
            for d in _get("/me/player/devices")["devices"]]


@mcp.tool()
def transfer_playback(device_id: str, start_playing: bool = True) -> str:
    """Move playback to another device."""
    _call("PUT", "/me/player", json={"device_ids": [device_id], "play": start_playing})
    return "Device switched."


# --- Playlists ---

@mcp.tool()
def list_playlists() -> list[dict]:
    """List the user's playlists."""
    return [{**_brief(p), "owner": p["owner"].get("display_name")}
            for p in _pages("/me/playlists") if p]


@mcp.tool()
def get_playlist(playlist_id: str) -> list[dict]:
    """List a playlist's songs in order (position is 1-based).
    Only works for playlists the user owns or collaborates on."""
    songs = []
    for position, entry in enumerate(_pages(f"/playlists/{playlist_id}/items"), start=1):
        item = entry.get("item") or entry.get("track")
        if item:
            songs.append({"position": position, "name": _name(item), "uri": item["uri"]})
    return songs


@mcp.tool()
def create_playlist(name: str, description: str = "") -> dict:
    """Create a new playlist."""
    body = {"name": name, "description": description, "public": False}
    return _brief(_call("POST", "/me/playlists", json=body).json())


@mcp.tool()
def add_to_playlist(playlist_id: str, uris: list[str]) -> str:
    """Append songs to a playlist (up to 100 at a time)."""
    _call("POST", f"/playlists/{playlist_id}/items", json={"uris": uris})
    return f"Added {len(uris)} song(s)."


@mcp.tool()
def remove_from_playlist(playlist_id: str, uris: list[str]) -> str:
    """Remove songs from a playlist. If a song appears more than once, every copy is removed.
    Before calling, tell the user which songs will be removed."""
    _call("DELETE", f"/playlists/{playlist_id}/items", json={"items": [{"uri": u} for u in uris]})
    return f"Removed {len(uris)} song(s) from the playlist."


@mcp.tool()
def move_in_playlist(playlist_id: str, from_position: int, to_position: int) -> str:
    """Move a song from from_position to to_position (1-based)."""
    start, target = from_position - 1, to_position - 1
    # Spotify counts insert_before against the order before the move
    insert_before = target + 1 if target > start else target
    _call("PUT", f"/playlists/{playlist_id}/items",
          json={"range_start": start, "insert_before": insert_before})
    return f"Moved the song at position {from_position} to position {to_position}."


@mcp.tool()
def update_playlist(playlist_id: str, name: str | None = None,
                    description: str | None = None, public: bool | None = None) -> str:
    """Change a playlist's name, description or public visibility."""
    changes = {"name": name, "description": description, "public": public}
    body = {key: value for key, value in changes.items() if value is not None}
    if not body:
        return "Nothing to change was given."
    _call("PUT", f"/playlists/{playlist_id}", json=body)
    return "Playlist updated."


# Spotify's limit for the base64-encoded cover
COVER_LIMIT = 256 * 1024


def _cover_data(image_path: str) -> bytes:
    """Returns the image as base64 JPEG that fits Spotify's limit."""
    with Image.open(Path(image_path).expanduser()) as original:
        # Phone photos store rotation in metadata
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((640, 640))
    for quality in range(90, 0, -10):
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=quality)
        data = base64.b64encode(buffer.getvalue())
        if len(data) <= COVER_LIMIT:
            return data
    raise RuntimeError("The image could not be made small enough for Spotify.")


@mcp.tool()
def set_playlist_cover(playlist_id: str, image_path: str) -> str:
    """Set a playlist's cover from a local image file (JPEG, PNG, ...). Square images look best.
    The old cover cannot be restored, so confirm with the user before calling."""
    _call("PUT", f"/playlists/{playlist_id}/images", content=_cover_data(image_path),
          headers={"Content-Type": "image/jpeg"})
    return "Cover updated."


@mcp.tool()
def delete_playlist(playlist_id: str) -> str:
    """Delete a playlist from the user's library (unfollow it).
    Before calling, get the user's explicit confirmation, naming the playlist."""
    _call("DELETE", "/me/library", params={"uris": f"spotify:playlist:{playlist_id}"})
    return "Playlist deleted."


# --- Library and listening history ---

@mcp.tool()
def get_library(kind: Literal["tracks", "albums", "shows", "episodes"] = "tracks", offset: int = 0) -> dict:
    """List liked songs, or saved albums, podcasts or episodes.
    total is the full count; pass offset to get more."""
    page = _get(f"/me/{kind}", offset=offset)
    return {"total": page["total"], "items": [_brief(e[kind[:-1]]) for e in page["items"]]}


@mcp.tool()
def save_to_library(uris: list[str]) -> str:
    """Like, save or follow tracks, albums, episodes, podcasts or artists (up to 40)."""
    _call("PUT", "/me/library", params={"uris": ",".join(uris)})
    return f"Added {len(uris)} item(s) to the library."


@mcp.tool()
def remove_from_library(uris: list[str]) -> str:
    """Unlike or unfollow (up to 40). Before calling, tell the user what will be removed."""
    _call("DELETE", "/me/library", params={"uris": ",".join(uris)})
    return f"Removed {len(uris)} item(s) from the library."


@mcp.tool()
def check_library(uris: list[str]) -> dict[str, bool]:
    """Check whether uris are in the library."""
    return dict(zip(uris, _get("/me/library/contains", uris=",".join(uris))))


@mcp.tool()
def followed_artists() -> list[dict]:
    """List followed artists."""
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
    """Most played tracks or artists. short_term ~4 weeks, medium_term ~6 months,
    long_term ~1 year or more. Use this for recommendations, then find them with search."""
    return [_brief(i) for i in _get(f"/me/top/{kind}", time_range=time_range)["items"]]


@mcp.tool()
def recently_played() -> list[dict]:
    """Recently played songs."""
    return [{**_brief(e["track"]), "played_at": e["played_at"]}
            for e in _get("/me/player/recently-played")["items"]]


if __name__ == "__main__":
    mcp.run()
