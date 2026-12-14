"""Python client for NeuroInfoAPI.

- :class:`NeuroInfoApiClient` - synchronous HTTP client
- :class:`AsyncNeuroInfoApiClient` - asyncio HTTP client
- :class:`NeuroInfoApiWebsocketClient` - asyncio WebSocket client for real-time events

API docs: https://neuroinfoapi.dev/api/docs

Single-file version of the ``neuroinfoapi-client`` package (v2.12.0).
Drop this file into your project and install the dependencies:
``pip install httpx websockets typing_extensions``
"""

from __future__ import annotations

import asyncio
import enum
import inspect
import json
import logging
import os
import random
import re
import threading
import warnings
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Literal, Mapping, Optional, overload, Set, Union
from urllib.parse import urlencode, urlsplit, urlunsplit

import httpx
from typing_extensions import NotRequired, TypedDict, TypeIs
from websockets.asyncio.client import ClientConnection, connect as _ws_connect
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.protocol import State
from websockets.uri import parse_uri

__version__ = "2.12.0"

__all__ = [
    "__version__",
    "AsyncNeuroInfoApiClient",
    "NeuroApiError",
    "NeuroInfoApiClient",
    "NeuroInfoApiWebsocketClient",
    "utils",
]


# ==================== errors ====================


class NeuroApiError(Exception):
    """Error returned by the API or raised by the client.

    ``code`` is the API error code (e.g. ``"SB1"``) or a client code such as
    ``"NETWORK"``, ``"HTTP_ERROR"``, ``"INVALID_JSON"``, ``"WS_ERROR"`` ...
    """

    def __init__(
        self,
        code: str,
        message: str,
        status: Optional[int] = None,
        timestamp: Optional[int] = None,
        path: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.timestamp = timestamp
        self.path = path

    def __repr__(self) -> str:
        return f"NeuroApiError(code={self.code!r}, message={self.message!r}, status={self.status!r})"

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


# ==================== types ====================


# ----- Twitch -----


class TwitchChannel(TypedDict):
    id: str
    name: str
    displayName: str
    profileImageUrl: Optional[str]


class StreamGame(TypedDict):
    id: str
    name: str


class StreamMetadata(TypedDict):
    title: str
    game: StreamGame
    language: str
    isMature: bool


class StreamOnlineData(StreamMetadata):
    isLive: Literal[True]
    id: str
    tags: List[str]
    viewerCount: int
    startedAt: int
    thumbnailUrl: str


class StreamOfflineData(TypedDict):
    isLive: Literal[False]


class TwitchOfflineStreamData(TypedDict):
    isLive: Literal[False]
    title: Optional[str]
    game: Optional[StreamGame]
    language: Optional[str]
    tags: Optional[List[str]]
    isMature: Optional[bool]


class TwitchLiveStreamState(StreamOnlineData):
    channel: Optional[TwitchChannel]
    currentScheduleEntry: Optional[ScheduleEntry]
    """Schedule entry the running stream belongs to, ``None`` for an unscheduled stream."""
    nextScheduleEntry: Optional[ScheduleEntry]
    """First upcoming ``normal``/``TBD`` entry, never the same as ``currentScheduleEntry``."""


class TwitchOfflineStreamState(TwitchOfflineStreamData):
    channel: Optional[TwitchChannel]
    nextScheduleEntry: Optional[ScheduleEntry]
    """First upcoming ``normal``/``TBD`` entry."""


TwitchStreamState = Union[TwitchLiveStreamState, TwitchOfflineStreamState]
"""Current stream state. Check ``stream["isLive"]`` and the live-only keys
(``id``, ``viewerCount``, ``startedAt``, ``thumbnailUrl``, ``currentScheduleEntry``) become available."""


class TwitchVod(TypedDict):
    id: str
    streamId: str
    title: str
    url: str
    viewable: str
    type: str
    language: str
    duration: str
    viewCount: int
    createdAt: int
    publishedAt: int
    thumbnailUrl: str


class TwitchArchivedVodAvailable(TwitchVod):
    isAvailable: Literal[True]
    """The VOD is still on Twitch."""


class TwitchArchivedVodUnavailable(TwitchVod):
    isAvailable: Literal[False]
    """The VOD is no longer on Twitch, ``url`` and ``thumbnailUrl`` don't work anymore."""
    unavailableSince: int
    """When the VOD was first missing on Twitch (Unix timestamp in ms)."""


TwitchArchivedVod = Union[TwitchArchivedVodAvailable, TwitchArchivedVodUnavailable]
"""Last known VOD data from Twitch. It stays after Twitch deleted the VOD,
so check ``vod["isAvailable"]`` before linking to it; ``unavailableSince`` only exists if it is ``False``."""


class TwitchArchivedGame(StreamGame):
    """Category of an archived stream; it lasts until the next one starts or the stream ends."""

    startedAt: int
    """When the stream switched to this category (Unix timestamp in ms)."""


class TwitchArchivedStream(TypedDict):
    """Stream of the main channel from ``GET /twitch/streams``."""

    streamId: str
    startedAt: int
    endedAt: Optional[int]
    """``None`` while the stream is live, or if the end is unknown."""
    title: str
    """Last title of the stream."""
    games: List[TwitchArchivedGame]
    """Categories of the stream, oldest first; the last one is the current/final category. Can be empty if unknown."""
    vod: Optional[TwitchArchivedVod]
    """``None`` if no VOD is known (yet)."""


# ----- Schedule -----

ScheduleStatus = Literal["auto_twitch", "auto_discord", "confirmed"]
ScheduleEntryType = Literal["normal", "offline", "canceled", "TBD", "unknown"]


class ScheduleEntry(TypedDict):
    day: int
    """0-6, Sunday-Saturday"""
    time: int
    """Unix timestamp in milliseconds"""
    message: str
    type: ScheduleEntryType
    segments: List[str]
    """Segments printed on the schedule image, e.g. ``["MINIGAMES", "SKYRIM"]``."""


class ScheduleData(TypedDict):
    year: int
    week: int
    schedule: List[ScheduleEntry]
    status: ScheduleStatus
    imageUrl: Optional[str]


class LatestScheduleData(ScheduleData):
    hasActiveSubathon: bool


ScheduleWeeksResponse = Dict[str, List[int]]
"""Available week numbers grouped by year (JSON keys are strings)."""


class ScheduleSearchCursor(TypedDict):
    year: int
    week: int


class ScheduleSearchResultItem(TypedDict):
    foundDays: List[int]
    data: ScheduleData


class ScheduleSearchResponse(TypedDict):
    nextCursor: Optional[ScheduleSearchCursor]
    results: List[ScheduleSearchResultItem]


# ----- Schedule-linked streams -----


class ScheduleLinkedChannel(TypedDict):
    id: str
    name: str
    displayName: str
    profileImageUrl: Optional[str]


ScheduleLinkType = Literal["on", "collab"]
ScheduleLinkedStreamOnlineTrigger = Literal["streamStart", "scheduleTime", "fetch"]
ScheduleLinkedStreamOfflineReason = Literal["streamEnd", "noShow", "scheduleRemoved", "timeout"]


class ScheduleLinkedStreamInfo(TypedDict):
    status: Literal["live", "waiting"]
    channel: ScheduleLinkedChannel
    linkType: ScheduleLinkType
    scheduleEntry: ScheduleEntry
    stream: Union[StreamOnlineData, StreamOfflineData]


class ScheduleLinkedStreamOnlineData(TypedDict):
    trigger: ScheduleLinkedStreamOnlineTrigger
    channel: ScheduleLinkedChannel
    linkType: ScheduleLinkType
    scheduleEntry: ScheduleEntry
    stream: Union[StreamOnlineData, StreamOfflineData]


class ScheduleLinkedStreamUpdateData(TypedDict):
    channel: ScheduleLinkedChannel
    linkType: ScheduleLinkType
    scheduleEntry: ScheduleEntry
    stream: StreamMetadata


class ScheduleLinkedStreamOfflineData(TypedDict):
    reason: ScheduleLinkedStreamOfflineReason
    channel: ScheduleLinkedChannel
    linkType: ScheduleLinkType
    scheduleEntry: ScheduleEntry
    stream: StreamOfflineData


class StreamRaidData(TypedDict):
    channel: TwitchChannel
    viewerCount: int


# ----- Subathon -----


class SubathonGoal(TypedDict):
    name: str
    completed: bool
    reached: bool


class SubathonData(TypedDict):
    year: int
    name: str
    subcount: int
    goals: Dict[str, SubathonGoal]
    subcountMilestones: NotRequired[Dict[str, Dict[str, int]]]
    isActive: bool
    startTimestamp: NotRequired[int]
    endTimestamp: NotRequired[int]


SubathonYearsResponse = Dict[str, str]


class SubathonGoalUpdateData(TypedDict):
    year: int
    goalNumber: int
    goal: SubathonGoal
    subcount: int


# ----- Blog -----


class BlogEntryBodySection(TypedDict):
    header: str
    body: str


class BlogFeedEntry(TypedDict):
    title: str
    author: str
    url: str
    published: int
    updated: int
    content: NotRequired[List[BlogEntryBodySection]]
    rawContent: NotRequired[str]
    summary: str


class BlogFeedData(TypedDict):
    url: str
    lastUpdated: int
    title: str
    subtitle: str
    entries: List[BlogFeedEntry]


# ----- X feed -----

XFeedAccount = Literal["NeurosamaAI", "EvilNeuroAI", "Vedal987"]
XFeedEntryType = Literal["tweet", "reply", "retweet"]


class XFeedUser(TypedDict):
    username: str


class XFeedImageMedia(TypedDict):
    type: Literal["image"]
    url: str


class XFeedVideoMedia(TypedDict):
    type: Literal["video"]
    url: str
    posterUrl: NotRequired[str]
    mimeType: NotRequired[str]


XFeedMedia = Union[XFeedImageMedia, XFeedVideoMedia]


class XFeedPost(TypedDict):
    id: str
    content: str
    createdTimestamp: int
    media: List[XFeedMedia]


class XFeedReplyTo(XFeedUser):
    statusId: str
    url: str
    post: NotRequired[XFeedPost]


class XFeedEntry(TypedDict):
    id: str
    type: XFeedEntryType
    replyTo: NotRequired[XFeedReplyTo]
    retweetedBy: NotRequired[XFeedUser]
    author: XFeedUser
    url: str
    createdTimestamp: int
    content: str
    media: List[XFeedMedia]


class XFeedNewEntriesData(TypedDict):
    user: XFeedAccount
    entries: List[XFeedEntry]


# ----- Shop -----


class ShopImage(TypedDict):
    url: str
    altText: Optional[str]
    width: int
    height: int


class ShopMoney(TypedDict):
    amount: str
    currencyCode: str


class ShopSeo(TypedDict):
    title: Optional[str]
    description: Optional[str]


class ShopOption(TypedDict):
    name: str
    values: List[str]


class ShopSelectedOption(TypedDict):
    name: str
    value: str


class ShopVariant(TypedDict):
    id: str
    title: str
    sku: Optional[str]
    availableForSale: bool
    price: ShopMoney
    compareAtPrice: Optional[ShopMoney]
    selectedOptions: List[ShopSelectedOption]
    image: Optional[ShopImage]


class ShopCollection(TypedDict):
    id: str
    title: str


class ShopMetafield(TypedDict):
    namespace: str
    key: str
    type: str
    value: str
    reference: Optional[Dict[str, Any]]


class ShopProduct(TypedDict):
    id: str
    title: str
    handle: str
    url: str
    description: str
    descriptionHtml: str
    vendor: str
    productType: str
    tags: List[str]
    availableForSale: bool
    createdAt: int
    updatedAt: int
    publishedAt: int
    seo: ShopSeo
    options: List[ShopOption]
    images: List[ShopImage]
    variants: List[ShopVariant]
    collections: List[ShopCollection]
    metafields: List[ShopMetafield]


class ShopProductsUpdateData(TypedDict):
    products: List[ShopProduct]


# ----- WebSocket -----

WsEventType = Literal[
    "shopProductsUpdate",
    "blogFeedUpdate",
    "xFeedNewEntries",
    "xFeedUpdate",
    "streamOnline",
    "streamOffline",
    "streamUpdate",
    "secretneuroaccountOnline",
    "scheduleLinkedStreamOnline",
    "scheduleLinkedStreamUpdate",
    "scheduleLinkedStreamOffline",
    "streamRaidIncoming",
    "streamRaidOutgoing",
    "scheduleUpdate",
    "subathonUpdate",
    "subathonGoalUpdate",
]
"""Data events that can be subscribed to. ``xFeedUpdate`` is deprecated, use ``xFeedNewEntries``."""

WS_EVENT_TYPES: frozenset[str] = frozenset(WsEventType.__args__)  # type: ignore[attr-defined]

WsSystemEvent = Literal[
    "_connected",
    "_disconnected",
    "_reconnecting",
    "_reconnectFailed",
    "_error",
    "_message",
    "_pong",
    "_eventAdded",
    "_eventRemoved",
]
"""Events emitted by the client itself.

Callback arguments:

- ``_connected(session_id)``
- ``_disconnected(code, reason)``
- ``_reconnecting(attempt, delay_seconds)``
- ``_reconnectFailed()``
- ``_error(error)``
- ``_message(message)`` - every raw server message as dict
- ``_pong()``
- ``_eventAdded(event_type)`` / ``_eventRemoved(event_type)``
"""

WS_SYSTEM_EVENTS: frozenset[str] = frozenset(WsSystemEvent.__args__)  # type: ignore[attr-defined]

WsInvalidReason = Literal[
    "malformed",
    "unauthenticated",
    "missingEventtype",
    "invalidEventtype",
    "missingToken",
    "invalidToken",
    "authError",
]

AuthMethod = Literal["ticket", "header"]


# ==================== internal ====================


logger = logging.getLogger("neuroinfoapi_client")

API_VERSION = "v2"
USER_AGENT = f"niac_py@{__version__}"
DEFAULT_API_BASE_URL = f"neuroinfoapi.dev/api/{API_VERSION}"
DEFAULT_TIMEOUT = 10.0

_PROTOCOL_RE = re.compile(r"^(https?|wss?)://", re.IGNORECASE)
_ANY_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z\d+.-]*://")


@dataclass(frozen=True)
class ClientUrls:
    api: str
    websocket: str


def create_client_urls(api_base_url: Optional[str] = None, use_tls: Optional[bool] = None) -> ClientUrls:
    """Builds the HTTP and WebSocket base URLs from ``api_base_url`` (host + path, no protocol)."""
    raw = api_base_url if api_base_url is not None else DEFAULT_API_BASE_URL
    match = _PROTOCOL_RE.match(raw)
    protocol = match.group(1).lower() if match else None
    if protocol:
        warnings.warn(
            "Protocols in api_base_url are deprecated. Remove the protocol and use use_tls instead.",
            DeprecationWarning,
            stacklevel=3,
        )
    base = _PROTOCOL_RE.sub("", raw).strip("/")
    if not base or _ANY_SCHEME_RE.match(base) or "?" in base or "#" in base:
        raise ValueError("api_base_url must contain a host and API path without query or hash")
    tls = use_tls if use_tls is not None else (protocol.endswith("s") if protocol else True)
    return ClientUrls(
        api=f"{'https' if tls else 'http'}://{base}",
        websocket=f"{'wss' if tls else 'ws'}://{base}/ws",
    )


def derive_api_url(websocket_url: str) -> str:
    """Derives the HTTP API base URL from a full WebSocket URL."""
    parts = urlsplit(websocket_url)
    scheme = "http" if parts.scheme == "ws" else "https"
    path = re.sub(r"/ws(?:/.*)?$", "", parts.path)
    return urlunsplit((scheme, parts.netloc, path, "", "")).rstrip("/")


def parse_api_error(body: Any, status: Optional[int]):
    """Extracts the structured API error from a response body, if present."""
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict) and error.get("code") and error.get("message"):
        timestamp = error.get("timestamp")
        path = error.get("path")
        return NeuroApiError(
            str(error["code"]),
            str(error["message"]),
            status,
            int(timestamp) if isinstance(timestamp, (int, float)) else None,
            path if isinstance(path, str) else None,
        )
    return None


# ----- Boot check -----

_boot_check_lock = threading.Lock()
_boot_check_fired = False


def _run_boot_check(api_url: str, client_api_version: str) -> None:
    import httpx

    try:
        info_url = re.sub(r"/api/v\d+.*$", "/api", api_url) + "/info"
        resp = httpx.get(info_url, headers={"User-Agent": USER_AGENT}, timeout=DEFAULT_TIMEOUT)
        if not resp.is_success:
            return
        data = (resp.json() or {}).get("data") or {}
        latest = data.get("latestVersion")
        if not isinstance(latest, str) or latest == client_api_version:
            return
        versions = data.get("versions") or {}
        current = versions.get(client_api_version) or {}
        latest_info = versions.get(latest) or {}
        status = current.get("status")
        if status == "deprecated":
            sunset = current.get("sunset")
            logger.warning(
                "API %s is deprecated and will be turned off%s.",
                client_api_version,
                f" on {sunset}" if isinstance(sunset, str) else "",
            )
        elif status == "removed":
            docs = latest_info.get("docsUrl")
            logger.warning(
                "API %s is no longer available. Please update to the latest version.%s",
                client_api_version,
                f" See {docs}" if isinstance(docs, str) else "",
            )
        else:
            logger.warning(
                "API %s is not the latest version. The latest version is %s.", client_api_version, latest
            )
    except Exception:
        # Boot check is non-critical.
        pass


def boot_check(api_url: str, client_api_version: str = API_VERSION) -> None:
    """Runs once per process in a background thread and warns when the API version is outdated."""
    global _boot_check_fired
    if os.environ.get("NEUROINFOAPI_DISABLE_BOOT_CHECK"):
        return
    with _boot_check_lock:
        if _boot_check_fired:
            return
        _boot_check_fired = True
    threading.Thread(target=_run_boot_check, args=(api_url, client_api_version), daemon=True).start()


# ==================== client ====================


def _query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _clean_query(params: Optional[Mapping[str, Any]]) -> Optional[Dict[str, str]]:
    if params is None:
        return None
    return {key: _query_value(value) for key, value in params.items() if value is not None}


def _schedule_search_params(
    query: str,
    limit: Optional[int],
    year: Optional[int],
    sort: Optional[str],
    type: Optional[str],
    cursor: Optional[ScheduleSearchCursor],
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"query": query, "limit": limit, "year": year, "sort": sort, "type": type}
    if cursor:
        params["cursorYear"] = cursor["year"]
        params["cursorWeek"] = cursor["week"]
    return params


def _check_path(path: str) -> str:
    """Only API paths are allowed, so the token is never sent to a different host."""
    parts = urlsplit(path)
    if parts.scheme or parts.netloc or not path.startswith("/"):
        raise ValueError(f"Expected an API path like '/twitch/stream', got {path!r}")
    return path


def _parse_response(response: httpx.Response) -> Any:
    """Returns the unwrapped ``data`` of a response or raises :class:`NeuroApiError`."""
    try:
        body: Any = response.json()
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        if response.is_success and response.status_code not in (204, 205):
            raise NeuroApiError("INVALID_JSON", "Invalid JSON response", response.status_code) from None
        body = None

    if not response.is_success:
        raise parse_api_error(body, response.status_code) or NeuroApiError(
            "HTTP_ERROR", f"Request failed with status {response.status_code}", response.status_code
        )

    # Unwrap the { "data": ... } envelope.
    return body["data"] if isinstance(body, dict) and "data" in body else body


def _network_error(error: httpx.HTTPError) -> NeuroApiError:
    if isinstance(error, httpx.TimeoutException):
        return NeuroApiError("NETWORK", "Request timeout")
    return NeuroApiError("NETWORK", str(error) or "Network error")


class _BaseClient:
    def __init__(
        self,
        token: Optional[str],
        api_base_url: Optional[str],
        use_tls: Optional[bool],
        timeout: Optional[float],
        base_url: Optional[str],
    ) -> None:
        if api_base_url is None and base_url is not None:
            warnings.warn("base_url is deprecated. Use api_base_url with use_tls instead.", DeprecationWarning, stacklevel=3)
            self.api_url = base_url.rstrip("/")
        else:
            self.api_url = create_client_urls(api_base_url, use_tls).api
        if timeout is None or timeout < 0:
            timeout = DEFAULT_TIMEOUT
        self.timeout = timeout
        self._token: Optional[str] = token
        boot_check(self.api_url)

    def set_api_token(self, token: Optional[str]) -> None:
        """Sets the API token for authentication. Pass ``None`` to remove the token."""
        self._token = token

    def _headers(self) -> Dict[str, str]:
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
        if self._token is not None:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers


class NeuroInfoApiClient(_BaseClient):
    """Synchronous client for the NeuroInfoAPI.

    Methods return the data directly and raise :class:`NeuroApiError` on errors::

        client = NeuroInfoApiClient()
        try:
            stream = client.get_current_stream()
        except NeuroApiError as error:
            print(error.code, error.message)

    :param token: Optional API token. Required for VODs, ``get_schedule``, schedule search,
        ``get_subathon``, blog, X feed and shop.
    :param api_base_url: Host and API path without protocol. Default ``neuroinfoapi.dev/api/v2``.
    :param use_tls: Use HTTPS (default) or plain HTTP.
    :param timeout: Request timeout in seconds. Default ``10``.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        *,
        api_base_url: Optional[str] = None,
        use_tls: Optional[bool] = None,
        timeout: Optional[float] = None,
        base_url: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        super().__init__(token, api_base_url, use_tls, timeout, base_url)
        self._http = httpx.Client(base_url=self.api_url, timeout=self.timeout, transport=transport)

    def close(self) -> None:
        """Closes the underlying HTTP connection pool."""
        self._http.close()

    def __enter__(self) -> NeuroInfoApiClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def request(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Any:
        """Low-level GET request to an API path, e.g. ``client.request("/twitch/stream")``."""
        try:
            response = self._http.get(_check_path(path), params=_clean_query(params), headers=self._headers())
        except httpx.HTTPError as error:
            raise _network_error(error) from error
        return _parse_response(response)

    # ----- Twitch -----

    def get_current_stream(self) -> TwitchStreamState:
        """Current Twitch stream state. Check with ``utils.is_live(stream)``."""
        return self.request("/twitch/stream")

    def get_schedule_linked_streams(self) -> List[ScheduleLinkedStreamInfo]:
        """Channels watched right now because a schedule entry takes place on them."""
        return self.request("/twitch/scheduleLinkedStreams")

    def get_stream_archive(self, *, limit: Optional[int] = None, before: Optional[int] = None) -> List[TwitchArchivedStream]:
        """Archived streams, newest first, with their VOD data. Requires an API token.

        Pass the ``startedAt`` of the last stream as ``before`` to get the next page.
        """
        return self.request("/twitch/streams", {"limit": limit, "before": before})

    def get_archived_stream(self, by: Literal["streamId", "vodId"], id: str) -> TwitchArchivedStream:
        """An archived stream by its stream ID or the ID of its VOD
        (e.g. from ``twitch.tv/videos/<vodId>``). Requires an API token."""
        return self.request("/twitch/streams", {"vodId": id} if by == "vodId" else {"streamId": id})

    def get_all_vods(self) -> List[TwitchVod]:
        """Twitch VODs that are still available. Requires an API token.

        Deprecated, use :meth:`get_stream_archive` instead.
        """
        warnings.warn("get_all_vods() is deprecated. Use get_stream_archive() instead.", DeprecationWarning, stacklevel=2)
        return self.request("/twitch/vods")

    def get_vod(self, id: str) -> TwitchVod:
        """A VOD by stream ID, as long as it is still on Twitch. Requires an API token.

        Deprecated, use :meth:`get_archived_stream` instead.
        """
        warnings.warn('get_vod() is deprecated. Use get_archived_stream("streamId", id) instead.', DeprecationWarning, stacklevel=2)
        return self.request("/twitch/vod", {"id": id})

    # ----- Schedule -----

    def get_schedule(self, week: int, year: Optional[int] = None) -> ScheduleData:
        """Schedule for a specific week (and optional year). Requires an API token."""
        return self.request("/schedule", {"week": week, "year": year})

    def get_latest_schedule(self) -> LatestScheduleData:
        """Latest weekly schedule."""
        return self.request("/schedule/latest")

    def get_schedule_weeks(self) -> ScheduleWeeksResponse:
        """Available schedule weeks grouped by year."""
        return self.request("/schedule/weeks")

    def get_devstream_times(self) -> List[int]:
        """Devstream schedule timestamps."""
        return self.request("/devstream/times")

    def get_schedule_search(
        self,
        query: str,
        *,
        limit: Optional[int] = None,
        year: Optional[int] = None,
        sort: Optional[Literal["asc", "desc"]] = None,
        type: Optional[ScheduleEntryType] = None,
        cursor: Optional[ScheduleSearchCursor] = None,
    ) -> ScheduleSearchResponse:
        """Searches schedule entries by message text with optional filters and cursor pagination. Requires an API token."""
        return self.request("/schedule/search", _schedule_search_params(query, limit, year, sort, type, cursor))

    # ----- Subathon -----

    def get_current_subathons(self) -> List[SubathonData]:
        """Currently active subathons (error code ``SB1`` when there is none)."""
        return self.request("/subathon")

    def get_subathon(self, year: int) -> SubathonData:
        """Subathon data for a specific year. Requires an API token."""
        return self.request("/subathon", {"year": year})

    def get_subathon_years(self) -> SubathonYearsResponse:
        """Years for which subathon data is available."""
        return self.request("/subathon/years")

    # ----- Feeds (token required) -----

    def get_blog_feed(self, raw: bool = False) -> BlogFeedData:
        """Neuro-sama blog feed. Requires an API token."""
        return self.request("/blog", {"raw": True} if raw else None)

    def get_x_feed(self, user: XFeedAccount) -> List[XFeedEntry]:
        """Cached X feed for one of the supported accounts. Requires an API token."""
        return self.request("/x-feed", {"user": user})

    # ----- Shop (token required) -----

    def get_shop_products(self, currency: Optional[str] = None) -> List[ShopProduct]:
        """Full shop catalog. Requires an API token."""
        return self.request("/shop/products", {"currency": currency})

    def get_shop_product(self, id: str, currency: Optional[str] = None) -> ShopProduct:
        """A shop product by ID. Requires an API token."""
        return self.request("/shop/product", {"id": id, "currency": currency})


class AsyncNeuroInfoApiClient(_BaseClient):
    """Asynchronous (``asyncio``) client. Same methods as :class:`NeuroInfoApiClient`, but awaited::

        async with AsyncNeuroInfoApiClient() as client:
            stream = await client.get_current_stream()

    :param token: Optional API token. Required for VODs, ``get_schedule``, schedule search,
        ``get_subathon``, blog, X feed and shop.
    :param api_base_url: Host and API path without protocol. Default ``neuroinfoapi.dev/api/v2``.
    :param use_tls: Use HTTPS (default) or plain HTTP.
    :param timeout: Request timeout in seconds. Default ``10``.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        *,
        api_base_url: Optional[str] = None,
        use_tls: Optional[bool] = None,
        timeout: Optional[float] = None,
        base_url: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        super().__init__(token, api_base_url, use_tls, timeout, base_url)
        self._http = httpx.AsyncClient(base_url=self.api_url, timeout=self.timeout, transport=transport)

    async def aclose(self) -> None:
        """Closes the underlying HTTP connection pool."""
        await self._http.aclose()

    async def __aenter__(self) -> AsyncNeuroInfoApiClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def request(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Any:
        """Low-level GET request to an API path, e.g. ``await client.request("/twitch/stream")``."""
        try:
            response = await self._http.get(_check_path(path), params=_clean_query(params), headers=self._headers())
        except httpx.HTTPError as error:
            raise _network_error(error) from error
        return _parse_response(response)

    # ----- Twitch -----

    async def get_current_stream(self) -> TwitchStreamState:
        """Current Twitch stream state. Check with ``utils.is_live(stream)``."""
        return await self.request("/twitch/stream")

    async def get_schedule_linked_streams(self) -> List[ScheduleLinkedStreamInfo]:
        """Channels watched right now because a schedule entry takes place on them."""
        return await self.request("/twitch/scheduleLinkedStreams")

    async def get_stream_archive(self, *, limit: Optional[int] = None, before: Optional[int] = None) -> List[TwitchArchivedStream]:
        """Archived streams, newest first, with their VOD data. Requires an API token.

        Pass the ``startedAt`` of the last stream as ``before`` to get the next page.
        """
        return await self.request("/twitch/streams", {"limit": limit, "before": before})

    async def get_archived_stream(self, by: Literal["streamId", "vodId"], id: str) -> TwitchArchivedStream:
        """An archived stream by its stream ID or the ID of its VOD
        (e.g. from ``twitch.tv/videos/<vodId>``). Requires an API token."""
        return await self.request("/twitch/streams", {"vodId": id} if by == "vodId" else {"streamId": id})

    async def get_all_vods(self) -> List[TwitchVod]:
        """Twitch VODs that are still available. Requires an API token.

        Deprecated, use :meth:`get_stream_archive` instead.
        """
        warnings.warn("get_all_vods() is deprecated. Use get_stream_archive() instead.", DeprecationWarning, stacklevel=2)
        return await self.request("/twitch/vods")

    async def get_vod(self, id: str) -> TwitchVod:
        """A VOD by stream ID, as long as it is still on Twitch. Requires an API token.

        Deprecated, use :meth:`get_archived_stream` instead.
        """
        warnings.warn('get_vod() is deprecated. Use get_archived_stream("streamId", id) instead.', DeprecationWarning, stacklevel=2)
        return await self.request("/twitch/vod", {"id": id})

    # ----- Schedule -----

    async def get_schedule(self, week: int, year: Optional[int] = None) -> ScheduleData:
        """Schedule for a specific week (and optional year). Requires an API token."""
        return await self.request("/schedule", {"week": week, "year": year})

    async def get_latest_schedule(self) -> LatestScheduleData:
        """Latest weekly schedule."""
        return await self.request("/schedule/latest")

    async def get_schedule_weeks(self) -> ScheduleWeeksResponse:
        """Available schedule weeks grouped by year."""
        return await self.request("/schedule/weeks")

    async def get_devstream_times(self) -> List[int]:
        """Devstream schedule timestamps."""
        return await self.request("/devstream/times")

    async def get_schedule_search(
        self,
        query: str,
        *,
        limit: Optional[int] = None,
        year: Optional[int] = None,
        sort: Optional[Literal["asc", "desc"]] = None,
        type: Optional[ScheduleEntryType] = None,
        cursor: Optional[ScheduleSearchCursor] = None,
    ) -> ScheduleSearchResponse:
        """Searches schedule entries by message text with optional filters and cursor pagination. Requires an API token."""
        return await self.request("/schedule/search", _schedule_search_params(query, limit, year, sort, type, cursor))

    # ----- Subathon -----

    async def get_current_subathons(self) -> List[SubathonData]:
        """Currently active subathons (error code ``SB1`` when there is none)."""
        return await self.request("/subathon")

    async def get_subathon(self, year: int) -> SubathonData:
        """Subathon data for a specific year. Requires an API token."""
        return await self.request("/subathon", {"year": year})

    async def get_subathon_years(self) -> SubathonYearsResponse:
        """Years for which subathon data is available."""
        return await self.request("/subathon/years")

    # ----- Feeds (token required) -----

    async def get_blog_feed(self, raw: bool = False) -> BlogFeedData:
        """Neuro-sama blog feed. Requires an API token."""
        return await self.request("/blog", {"raw": True} if raw else None)

    async def get_x_feed(self, user: XFeedAccount) -> List[XFeedEntry]:
        """Cached X feed for one of the supported accounts. Requires an API token."""
        return await self.request("/x-feed", {"user": user})

    # ----- Shop (token required) -----

    async def get_shop_products(self, currency: Optional[str] = None) -> List[ShopProduct]:
        """Full shop catalog. Requires an API token."""
        return await self.request("/shop/products", {"currency": currency})

    async def get_shop_product(self, id: str, currency: Optional[str] = None) -> ShopProduct:
        """A shop product by ID. Requires an API token."""
        return await self.request("/shop/product", {"id": id, "currency": currency})


# ==================== websocket ====================


Callback = Callable[..., Union[None, Awaitable[None]]]
F = Any  # decorated function, returned unchanged

MAX_RECONNECT_DELAY = 30.0


class _same_origin_connect(_ws_connect):
    """Follows redirects only to the same host, so the token is never sent anywhere else."""

    def process_redirect(self, exc: Exception) -> Union[Exception, str]:
        result = super().process_redirect(exc)
        if isinstance(result, str):
            old, new = parse_uri(self.uri), parse_uri(result)  # fills in default ports (443/80)
            if (old.secure, old.host, old.port) != (new.secure, new.host, new.port):
                return NeuroApiError("WS_ERROR", f"Refusing to follow redirect to another host: {result}")
        return result


class _SubState(enum.Enum):
    UNSUBSCRIBED = "unsubscribed"
    SUBSCRIBING = "subscribing"
    SUBSCRIBED = "subscribed"
    UNSUBSCRIBING = "unsubscribing"


@dataclass(eq=False)
class _Subscription:
    listeners: List[Callback] = field(default_factory=list)
    state: _SubState = _SubState.UNSUBSCRIBED


class NeuroInfoApiWebsocketClient:
    """WebSocket client with automatic reconnect, heartbeat and subscription recovery.

    Register listeners with :meth:`on` (works as decorator, too), then call :meth:`run`::

        ws = NeuroInfoApiWebsocketClient("your-api-token")

        @ws.on("streamOnline")
        def on_online(data, timestamp):
            print("Live:", data["title"])

        ws.run()  # blocks until Ctrl+C or ws.stop()

    In ``async`` code use ``await ws.connect()`` and ``await ws.wait_closed()`` instead.

    Callbacks may be normal functions or ``async`` functions. Data events receive
    ``(data, timestamp)``; see :data:`~neuroinfoapi_client.types.WsSystemEvent`
    for the arguments of the ``_``-prefixed system events.

    All durations are in **seconds**.

    :param token: API token (required).
    :param auth_method: ``"header"`` (default) sends ``Authorization: Bearer`` in the handshake,
        ``"ticket"`` fetches a one-time ticket via HTTP first.
    :param auto_reconnect: Reconnect automatically after a lost connection. Default ``True``.
    :param max_reconnect_attempts: Give up after this many failed attempts (``0`` = unlimited). Default ``10``.
    :param reconnect_base_delay: Base delay for exponential backoff. Default ``1.0``.
    :param heartbeat_monitoring: Send JSON pings and reconnect when no pong arrives. Default ``True``.
    :param heartbeat_interval: Ping interval, minimum ``5``. Default ``30``.
    :param heartbeat_timeout: Pong timeout, minimum ``1``. Default ``10``.
    :param connect_timeout: Timeout for ticket fetch, handshake and welcome message, minimum ``1``. Default ``15``.
    :param websocket_url: Full WebSocket URL override (otherwise derived from ``api_base_url``/``use_tls``).
    """

    def __init__(
        self,
        token: str,
        *,
        api_base_url: Optional[str] = None,
        use_tls: Optional[bool] = None,
        websocket_url: Optional[str] = None,
        auth_method: AuthMethod = "header",
        auto_reconnect: bool = True,
        max_reconnect_attempts: int = 10,
        reconnect_base_delay: float = 1.0,
        heartbeat_monitoring: bool = True,
        heartbeat_interval: float = 30.0,
        heartbeat_timeout: float = 10.0,
        connect_timeout: float = 15.0,
    ) -> None:
        if auth_method not in ("header", "ticket"):
            raise ValueError('auth_method must be "header" or "ticket"')
        self._token = token
        self.auth_method: AuthMethod = auth_method

        if websocket_url:
            api = create_client_urls(api_base_url, use_tls).api if api_base_url is not None else derive_api_url(websocket_url)
            self._api_url, self._ws_url = api, websocket_url
        else:
            urls = create_client_urls(api_base_url, use_tls)
            self._api_url, self._ws_url = urls.api, urls.websocket

        self.auto_reconnect = auto_reconnect
        self.max_reconnect_attempts = max_reconnect_attempts
        self.reconnect_base_delay = reconnect_base_delay
        self.heartbeat_interval = heartbeat_interval
        self.heartbeat_timeout = heartbeat_timeout
        self.connect_timeout = connect_timeout
        self._heartbeat_monitoring = heartbeat_monitoring

        self._subs: Dict[str, _Subscription] = {}
        self._system: Dict[str, List[Callback]] = {}

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._runner: Optional[asyncio.Task[None]] = None
        self._connected_future: Optional[asyncio.Future[None]] = None
        self._restart_future: Optional[asyncio.Future[None]] = None
        self._connect_waiters = 0
        self._ws: Optional[ClientConnection] = None
        self._session_id: Optional[str] = None
        self._closing = False
        self._reconnect_attempts = 0
        self._heartbeat_task: Optional[asyncio.Task[None]] = None
        self._pong_event: Optional[asyncio.Event] = None
        self._heartbeat_timed_out = False
        self._background: Set[asyncio.Task[Any]] = set()

        boot_check(self._api_url)

    # ----- settings -----

    @property
    def max_reconnect_attempts(self) -> int:
        """Maximum number of reconnect attempts. ``0`` means unlimited."""
        return self._max_reconnect_attempts

    @max_reconnect_attempts.setter
    def max_reconnect_attempts(self, value: int) -> None:
        self._max_reconnect_attempts = max(0, int(value))

    @property
    def reconnect_base_delay(self) -> float:
        """Base delay in seconds for the exponential reconnect backoff (minimum 0.1)."""
        return self._reconnect_base_delay

    @reconnect_base_delay.setter
    def reconnect_base_delay(self, value: float) -> None:
        self._reconnect_base_delay = max(0.1, float(value))

    @property
    def heartbeat_interval(self) -> float:
        """Seconds between JSON pings (minimum 5)."""
        return self._heartbeat_interval

    @heartbeat_interval.setter
    def heartbeat_interval(self, value: float) -> None:
        self._heartbeat_interval = max(5.0, float(value))

    @property
    def heartbeat_timeout(self) -> float:
        """Seconds to wait for a pong (minimum 1)."""
        return self._heartbeat_timeout

    @heartbeat_timeout.setter
    def heartbeat_timeout(self, value: float) -> None:
        self._heartbeat_timeout = max(1.0, float(value))

    @property
    def connect_timeout(self) -> float:
        """Seconds allowed for ticket fetch, handshake and welcome message (minimum 1)."""
        return self._connect_timeout

    @connect_timeout.setter
    def connect_timeout(self, value: float) -> None:
        self._connect_timeout = max(1.0, float(value))

    @property
    def heartbeat_monitoring(self) -> bool:
        """Send JSON pings and treat a missing pong as a lost connection."""
        return self._heartbeat_monitoring

    @heartbeat_monitoring.setter
    def heartbeat_monitoring(self, value: bool) -> None:
        if self._heartbeat_monitoring == value:
            return
        self._heartbeat_monitoring = value
        if not self.is_connected or self._ws is None:
            return
        if value:
            self._start_heartbeat(self._ws)
        else:
            self._stop_heartbeat()

    # ----- state -----

    @property
    def is_connected(self) -> bool:
        """``True`` when the socket is open and the server sent its welcome message."""
        return self._ws is not None and self._session_id is not None and self._ws.state is State.OPEN

    @property
    def session_id(self) -> Optional[str]:
        """Session ID from the server (``None`` while not connected)."""
        return self._session_id

    def get_session_id(self) -> Optional[str]:
        return self._session_id

    def get_subscribed_events(self) -> List[WsEventType]:
        """Event types the server confirmed as subscribed."""
        return [name for name, sub in self._subs.items() if sub.state is _SubState.SUBSCRIBED]  # type: ignore[misc]

    # ----- connection lifecycle -----

    async def connect(self) -> None:
        """Connects and waits for the server's welcome message.

        Raises :class:`NeuroApiError` when the first connection attempt fails. After a
        successful connect, lost connections are re-established in the background
        (see ``auto_reconnect``).
        """
        runner = self._runner
        if runner is not None and not runner.done() and self._connected_future is not None:
            await self._wait_connected(self._connected_future)
            return

        loop = asyncio.get_running_loop()
        self._loop = loop
        self._closing = False
        self._reconnect_attempts = 0
        future: asyncio.Future[None] = loop.create_future()
        self._connected_future = future
        self._runner = loop.create_task(self._run(future))
        await self._wait_connected(future)

    async def _wait_connected(self, future: asyncio.Future[None]) -> None:
        self._connect_waiters += 1
        try:
            await asyncio.shield(future)
        except asyncio.CancelledError:
            # The last waiting caller gave up (e.g. a timeout): do not keep connecting in the background.
            if self._connect_waiters == 1 and not future.done() and self._connected_future is future:
                future.cancel()
                self._closing = True
                self._spawn(self.disconnect())
            raise
        finally:
            self._connect_waiters -= 1

    async def disconnect(self) -> None:
        """Closes the connection and stops reconnecting. Listeners are kept."""
        self._closing = True
        runner, self._runner = self._runner, None
        if runner is not None and not runner.done() and runner is not asyncio.current_task():
            runner.cancel()
            await asyncio.wait({runner})

        self._stop_heartbeat()
        ws, self._ws = self._ws, None
        self._session_id = None
        self._reset_subscriptions()
        restart, self._restart_future = self._restart_future, None
        if restart is not None and not restart.done():
            restart.set_exception(NeuroApiError("WS_CONNECT_CANCELLED", "Client was disconnected"))
        if ws is not None:
            try:
                await ws.close(1000, "Client disconnect")
            except Exception:  # noqa: BLE001
                pass
            self._emit_system("_disconnected", 1000, "Client disconnect")

    async def wait_closed(self) -> None:
        """Waits until the client stops: after :meth:`disconnect` or when reconnecting gave up.

        A token change with :meth:`set_token` does not count as stopping."""
        runner = self._runner
        if runner is not None and not runner.done():
            await asyncio.wait({runner})

    def run(self) -> None:
        """Connects and blocks until the client stops. No ``asyncio`` knowledge needed::

            ws = NeuroInfoApiWebsocketClient("your-api-token")
            ws.on("streamOnline", lambda data, timestamp: print("Live!"))
            ws.run()

        Stops on Ctrl+C, after :meth:`stop`, or when reconnecting gave up.
        Raises :class:`NeuroApiError` if the first connection fails.
        Inside ``async`` code use ``await connect()`` and ``await wait_closed()`` instead.
        """
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("run() cannot be used inside async code. Use 'await ws.connect()' and 'await ws.wait_closed()'.")

        async def main() -> None:
            try:
                await self.connect()
                await self.wait_closed()
            finally:
                await self.disconnect()

        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            pass

    def stop(self) -> None:
        """Disconnects without ``await``, e.g. from a callback or another thread. Ends :meth:`run`."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running: Optional[asyncio.AbstractEventLoop] = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._spawn(self.disconnect())
        else:
            loop.call_soon_threadsafe(lambda: self._spawn(self.disconnect()))

    async def set_token(self, token: str) -> None:
        """Updates the token and reconnects with it if the client is connected.

        Raises :class:`NeuroApiError` (and stops the client) if the new token is rejected.
        While the client is reconnecting, the next attempt simply uses the new token.
        """
        self._token = token
        ws = self._ws
        if self._runner is None or self._runner.done() or ws is None or not self.is_connected:
            return
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._connected_future = self._restart_future = future
        await ws.close(1000, "Token changed")
        await asyncio.shield(future)

    async def set_api_token(self, token: str) -> None:
        """Alias of :meth:`set_token`."""
        await self.set_token(token)

    async def destroy(self) -> None:
        """Removes all listeners and disconnects."""
        self._subs.clear()
        self._system.clear()
        await self.disconnect()

    async def __aenter__(self) -> "NeuroInfoApiWebsocketClient":
        await self.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.disconnect()

    # ----- listeners -----

    @overload
    def on(self, event: Union[WsEventType, WsSystemEvent], callback: Callback) -> Callable[[], None]: ...
    @overload
    def on(self, event: Union[WsEventType, WsSystemEvent], callback: None = None) -> Callable[[F], F]: ...

    def on(self, event: str, callback: Optional[Callback] = None) -> Any:
        """Registers a listener for a data event (e.g. ``"streamOnline"``) or a system event (e.g. ``"_connected"``).

        Called with a callback it returns an unsubscribe function. Without a
        callback it works as a decorator and returns the decorated function.
        Data events are subscribed on the server automatically.
        """
        if callback is None:

            def decorator(fn: F) -> F:
                self.on(event, fn)  # type: ignore[arg-type]
                return fn

            return decorator

        if event in WS_EVENT_TYPES:
            if event == "xFeedUpdate":
                warnings.warn("xFeedUpdate is deprecated. Subscribe to xFeedNewEntries instead.", DeprecationWarning, stacklevel=2)
            sub = self._subs.get(event)
            if sub is None:
                sub = self._subs[event] = _Subscription()
            entry = callback
            sub.listeners.append(entry)
            self._sync_subscription(event, sub)

            def unsubscribe() -> None:
                self._remove_event_listener(event, entry)

            return unsubscribe

        if event in WS_SYSTEM_EVENTS:
            self._system.setdefault(event, []).append(callback)
            return lambda: self.off(event, callback)  # type: ignore[arg-type]

        raise ValueError(f"Unknown event: {event!r}")

    def off(self, event: Union[WsEventType, WsSystemEvent], callback: Callback) -> None:
        """Removes a listener registered with :meth:`on`."""
        if event in WS_EVENT_TYPES:
            self._remove_event_listener(event, callback)
            return
        listeners = self._system.get(event)
        if listeners and callback in listeners:
            listeners.remove(callback)
            if not listeners:
                del self._system[event]

    def request_event_list(self) -> None:
        """Asks the server for subscribed/available events. The answer arrives as ``_message``."""
        self._send_soon({"type": "listEvents", "data": {}})

    # ----- internals: runner -----

    async def _run(self, future: asyncio.Future[None]) -> None:
        initial = True
        try:
            while True:
                try:
                    ws = await self._open_connection()
                except asyncio.CancelledError:
                    raise
                except Exception as error:  # noqa: BLE001
                    parsed = _to_ws_error(error)
                    if initial:
                        if not future.done():
                            future.set_exception(parsed)
                        return
                    self._emit_system("_error", parsed)
                    if not await self._wait_before_reconnect():
                        return
                    continue

                if initial:
                    initial = False
                    if not future.done():
                        future.set_result(None)

                code, reason = await self._read_loop(ws)
                self._stop_heartbeat()
                if self._ws is ws:
                    self._ws = None
                    self._session_id = None
                    self._reset_subscriptions()
                self._emit_system("_disconnected", code, reason)

                restart, self._restart_future = self._restart_future, None
                if self._closing:
                    return
                if restart is not None:
                    # set_token(): reconnect right away; a failure is reported to set_token().
                    future, initial = restart, True
                    self._reconnect_attempts = 0
                    continue
                if not self.auto_reconnect:
                    return
                if not await self._wait_before_reconnect():
                    return
        except asyncio.CancelledError:
            if not future.done():
                future.set_exception(NeuroApiError("WS_CONNECT_CANCELLED", "WebSocket connection was cancelled"))
            raise

    async def _wait_before_reconnect(self) -> bool:
        if self._closing or not self.auto_reconnect:
            return False
        if self.max_reconnect_attempts > 0 and self._reconnect_attempts >= self.max_reconnect_attempts:
            self._emit_system("_reconnectFailed")
            return False
        # Exponential backoff with jitter, capped at 30 seconds.
        delay = min(self.reconnect_base_delay * 2**self._reconnect_attempts + random.random(), MAX_RECONNECT_DELAY)
        self._reconnect_attempts += 1
        self._emit_system("_reconnecting", self._reconnect_attempts, delay)
        await asyncio.sleep(delay)
        return not self._closing and self.auto_reconnect

    async def _open_connection(self) -> ClientConnection:
        ws: Optional[ClientConnection] = None

        async def open_and_wait_welcome() -> ClientConnection:
            nonlocal ws
            url = self._ws_url
            headers: Dict[str, str] = {}
            if self.auth_method == "header":
                headers["Authorization"] = f"Bearer {self._token}"
            else:
                url = _with_query(url, ticket=await self._fetch_ticket())

            ws = await _same_origin_connect(
                url,
                additional_headers=headers,
                user_agent_header=USER_AGENT,
                ping_interval=None,  # JSON heartbeat below; protocol pings from the server are still answered
                close_timeout=5,
                max_size=64 * 1024 * 1024,
            )
            while True:
                message = _parse(await ws.recv())
                if message is None:
                    continue
                if message.get("type") == "invalid":
                    data = message.get("data") or {}
                    raise NeuroApiError("WS_INVALID", str(data.get("message") or data.get("reason") or "Invalid"))
                if message.get("type") == "welcome":
                    self._on_welcome(ws, message)
                    return ws

        try:
            return await asyncio.wait_for(open_and_wait_welcome(), self.connect_timeout)
        except BaseException:
            if ws is not None and self._ws is not ws:
                ws.transport.abort()
            raise

    def _on_welcome(self, ws: ClientConnection, message: Dict[str, Any]) -> None:
        self._reconnect_attempts = 0
        self._ws = ws
        self._session_id = str((message.get("data") or {}).get("sessionId"))
        self._heartbeat_timed_out = False
        for name, sub in list(self._subs.items()):
            sub.state = _SubState.UNSUBSCRIBED
            self._sync_subscription(name, sub)
        self._start_heartbeat(ws)
        self._emit_system("_connected", self._session_id)
        self._emit_system("_message", message)

    async def _read_loop(self, ws: ClientConnection) -> "tuple[int, str]":
        try:
            async for raw in ws:
                if self._ws is ws:
                    self._handle_raw(raw)
        except ConnectionClosed:
            pass
        if self._heartbeat_timed_out:
            return 4002, "Heartbeat timeout"
        return (ws.close_code if ws.close_code is not None else 1006), (ws.close_reason or "")

    async def _fetch_ticket(self) -> str:
        try:
            async with httpx.AsyncClient(timeout=self.connect_timeout) as http:
                response = await http.get(
                    f"{self._api_url}/ws/ticket",
                    headers={"Authorization": f"Bearer {self._token}", "User-Agent": USER_AGENT},
                )
        except httpx.HTTPError as error:
            raise NeuroApiError("TICKET_ERROR", f"Failed to fetch connection ticket: {error}") from error

        try:
            body = response.json()
        except ValueError:
            body = None
        if not response.is_success:
            api_error = parse_api_error(body, response.status_code)
            detail = api_error.message if api_error else f"Request failed with status {response.status_code}"
            raise NeuroApiError("TICKET_ERROR", f"Failed to fetch connection ticket: {detail}", response.status_code)
        ticket = ((body or {}).get("data") or {}).get("ticket") if isinstance(body, dict) else None
        if not ticket:
            raise NeuroApiError("TICKET_ERROR", "Invalid ticket response from server")
        return str(ticket)

    # ----- internals: heartbeat -----

    def _start_heartbeat(self, ws: ClientConnection) -> None:
        self._stop_heartbeat()
        if not self.heartbeat_monitoring:
            return
        self._pong_event = asyncio.Event()
        self._heartbeat_task = asyncio.get_running_loop().create_task(self._heartbeat(ws, self._pong_event))

    def _stop_heartbeat(self) -> None:
        task, self._heartbeat_task = self._heartbeat_task, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()

    async def _heartbeat(self, ws: ClientConnection, pong: asyncio.Event) -> None:
        try:
            while self._ws is ws:
                pong.clear()
                await ws.send(json.dumps({"type": "ping", "data": {}}))
                try:
                    await asyncio.wait_for(pong.wait(), self.heartbeat_timeout)
                except asyncio.TimeoutError:
                    if self._ws is not ws:
                        return
                    self._emit_system("_error", NeuroApiError("WS_HEARTBEAT_TIMEOUT", "Heartbeat pong timeout"))
                    self._heartbeat_timed_out = True
                    # Do not wait for a close handshake on a dead connection.
                    ws.transport.abort()
                    return
                await asyncio.sleep(self.heartbeat_interval)
        except ConnectionClosed:
            pass

    # ----- internals: messages -----

    def _handle_raw(self, raw: Union[str, bytes]) -> None:
        message = _parse(raw)
        if message is None:
            self._emit_system("_error", NeuroApiError("WS_PARSE_ERROR", "Failed to parse message"))
            return

        kind = message.get("type")
        data = message.get("data")
        if not isinstance(data, dict):
            data = {}
        name = str(data.get("eventType"))
        if kind == "event":
            sub = self._subs.get(name)
            if sub is not None:
                for callback in list(sub.listeners):
                    self._invoke(callback, data.get("eventData"), data.get("timestamp"))
        elif kind in ("addSuccess", "removeSuccess"):
            sub = self._subs.get(name)
            expected = _SubState.SUBSCRIBING if kind == "addSuccess" else _SubState.UNSUBSCRIBING
            if sub is not None and sub.state is expected:
                # `subscribed: false` means the server already had that state, which is still the desired one.
                sub.state = _SubState.SUBSCRIBED if kind == "addSuccess" else _SubState.UNSUBSCRIBED
                self._emit_system("_eventAdded" if kind == "addSuccess" else "_eventRemoved", name)
                self._sync_subscription(name, sub)
        elif kind == "invalid":
            self._emit_system("_error", NeuroApiError("WS_INVALID", str(data.get("message") or data.get("reason"))))
        elif kind == "pong":
            if self._pong_event is not None:
                self._pong_event.set()
            self._emit_system("_pong")

        self._emit_system("_message", message)

    def _sync_subscription(self, name: str, sub: _Subscription) -> None:
        """Reconciles one event's server-side subscription with its local listeners."""
        if not self.is_connected:
            return
        wanted = len(sub.listeners) > 0
        if wanted and sub.state is _SubState.UNSUBSCRIBED:
            sub.state = _SubState.SUBSCRIBING
            self._send_soon({"type": "addEvent", "data": {"eventType": name}})
        elif not wanted and sub.state is _SubState.SUBSCRIBED:
            sub.state = _SubState.UNSUBSCRIBING
            self._send_soon({"type": "removeEvent", "data": {"eventType": name}})
        elif not wanted and sub.state is _SubState.UNSUBSCRIBED:
            self._remove_inactive(name, sub)

    def _reset_subscriptions(self) -> None:
        """A closed connection holds no server-side subscriptions."""
        for name, sub in list(self._subs.items()):
            sub.state = _SubState.UNSUBSCRIBED
            self._remove_inactive(name, sub)

    def _remove_inactive(self, name: str, sub: _Subscription) -> None:
        if self._subs.get(name) is sub and not sub.listeners and sub.state is _SubState.UNSUBSCRIBED:
            del self._subs[name]

    def _remove_event_listener(self, name: str, callback: Callback) -> None:
        sub = self._subs.get(name)
        if sub is None or callback not in sub.listeners:
            return
        sub.listeners.remove(callback)
        if sub.listeners:
            return
        # A closed connection holds no server-side subscription.
        if not self.is_connected:
            sub.state = _SubState.UNSUBSCRIBED
        self._sync_subscription(name, sub)
        self._remove_inactive(name, sub)

    def _send_soon(self, message: Dict[str, Any]) -> None:
        ws, loop = self._ws, self._loop
        if ws is None or loop is None or not self.is_connected:
            return
        payload = json.dumps(message)

        async def send() -> None:
            try:
                await ws.send(payload)
            except ConnectionClosed:
                pass

        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._spawn(send())
        else:
            loop.call_soon_threadsafe(lambda: self._spawn(send()))

    def _spawn(self, coroutine: Awaitable[Any]) -> None:
        task = asyncio.ensure_future(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    def _emit_system(self, event: str, *args: Any) -> None:
        for callback in list(self._system.get(event, ())):
            self._invoke(callback, *args)

    def _invoke(self, callback: Callback, *args: Any) -> None:
        """Calls a listener; exceptions are logged and never break the client."""
        try:
            result = callback(*args)
        except Exception:  # noqa: BLE001
            logger.exception("Error in NeuroInfoAPI WebSocket listener %r", callback)
            return
        if inspect.isawaitable(result):

            async def run() -> None:
                try:
                    await result
                except Exception:  # noqa: BLE001
                    logger.exception("Error in NeuroInfoAPI WebSocket listener %r", callback)

            self._spawn(run())


def _parse(raw: Union[str, bytes]) -> Optional[Dict[str, Any]]:
    try:
        message = json.loads(raw)
    except (ValueError, TypeError):
        return None
    return message if isinstance(message, dict) else None


def _with_query(url: str, **params: str) -> str:
    parts = urlsplit(url)
    query = f"{parts.query}&{urlencode(params)}" if parts.query else urlencode(params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def _to_ws_error(error: BaseException) -> NeuroApiError:
    if isinstance(error, NeuroApiError):
        return error
    if isinstance(error, asyncio.TimeoutError):
        return NeuroApiError("WS_CONNECT_TIMEOUT", "WebSocket connection timed out")
    if isinstance(error, InvalidStatus):
        status = error.response.status_code
        return NeuroApiError("WS_ERROR", f"Server rejected WebSocket connection with HTTP {status}", status)
    if isinstance(error, ConnectionClosed):
        code = error.rcvd.code if error.rcvd else 1006
        reason = (error.rcvd.reason if error.rcvd else "") or "Unknown reason"
        return NeuroApiError("WS_CLOSED", f"Connection closed: {reason}", code)
    return NeuroApiError("WS_ERROR", f"WebSocket connection error: {error}")


# ==================== utils ====================


class utils:
    """Small helpers for working with API data."""

    @staticmethod
    def is_live(stream: TwitchStreamState) -> TypeIs[TwitchLiveStreamState]:
        """``True`` when the stream is live. Type checkers then know the live-only keys
        (``id``, ``viewerCount``, ``startedAt``, ``thumbnailUrl``, ``currentScheduleEntry``) exist.

        Same as ``stream["isLive"] is True``; a plain ``if stream["isLive"]:`` works at
        runtime but does not narrow the type.
        """
        return stream["isLive"] is True


    @staticmethod
    def is_schedule_final(status: ScheduleStatus) -> bool:
        """The schedule was confirmed and will not change automatically anymore."""
        return status == "confirmed"


    @staticmethod
    def is_schedule_entry_online(entry: ScheduleEntry) -> bool:
        return entry["type"] in ("normal", "TBD")


    @staticmethod
    def is_schedule_entry_offline(entry: ScheduleEntry) -> bool:
        return entry["type"] in ("offline", "canceled")


    @staticmethod
    def is_schedule_entry_unknown(entry: ScheduleEntry) -> bool:
        return entry["type"] == "unknown"


    @staticmethod
    def has_schedule_image(schedule: ScheduleData) -> bool:
        image = schedule.get("imageUrl")
        return image is not None and image.strip() != ""


    # ----- Schedule-linked streams -----


    @staticmethod
    def is_link_type_on(data: Mapping[str, Any]) -> bool:
        """The entry takes place on this channel instead of the main channel, e.g. ``(on secretneuroaccount) Evil Stream``."""
        return data.get("linkType") == "on"


    @staticmethod
    def is_link_type_collab(data: Mapping[str, Any]) -> bool:
        """The channel is linked as a collab partner, e.g. ``w/ [Filian](...)``."""
        return data.get("linkType") == "collab"


    @staticmethod
    def is_trigger_stream_start(data: Mapping[str, Any]) -> bool:
        """The channel went live while it was watched."""
        return data.get("trigger") == "streamStart"


    @staticmethod
    def is_trigger_fetch(data: Mapping[str, Any]) -> bool:
        """The channel was already live when watching started."""
        return data.get("trigger") == "fetch"


    @staticmethod
    def is_trigger_schedule_time(data: Mapping[str, Any]) -> bool:
        """The scheduled time was reached. Sent once per entry whether live or not, see :func:`is_linked_stream_live`."""
        return data.get("trigger") == "scheduleTime"


    @staticmethod
    def is_reason_stream_end(data: Mapping[str, Any]) -> bool:
        return data.get("reason") == "streamEnd"


    @staticmethod
    def is_reason_no_show(data: Mapping[str, Any]) -> bool:
        """The channel did not go live after the scheduled time."""
        return data.get("reason") == "noShow"


    @staticmethod
    def is_reason_schedule_removed(data: Mapping[str, Any]) -> bool:
        return data.get("reason") == "scheduleRemoved"


    @staticmethod
    def is_reason_timeout(data: Mapping[str, Any]) -> bool:
        """Still live at the maximum watch time; the stream may continue without further events."""
        return data.get("reason") == "timeout"


    @staticmethod
    def did_linked_stream_happen(data: Mapping[str, Any]) -> bool:
        """The linked stream was live at some point (``streamEnd`` or ``timeout``)."""
        return data.get("reason") in ("streamEnd", "timeout")


    @staticmethod
    def is_linked_stream_live(data: Mapping[str, Any]) -> bool:
        """The channel of a schedule-linked event/entry is live right now."""
        stream = data.get("stream") or {}
        return bool(stream.get("isLive"))
