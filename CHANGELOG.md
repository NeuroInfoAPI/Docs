**⤴️ Back to the [README](README.md)**

It's definitely time to write a changelog for "important" changes to the docs. <br>
*<small>Date format: [DD.MM.YYYY]</small>*

## [14.12.2026]

### Added

- Added `channel.profileImageUrl` to the `scheduleLinkedStreamOnline`, `scheduleLinkedStreamUpdate` and `scheduleLinkedStreamOffline` WebSocket events and to `GET /twitch/scheduleLinkedStreams` ([websocket.md](websocket.md#schedule-linked-stream-events), [twitch.md](twitch.md#schedule-linked-streams)).
- Added `profileImageUrl` to `ScheduleLinkedChannel` in the TS/JS client and the Python client.

## [13.12.2026]

### Added

- Added the stream archive `GET /twitch/streams` (auth required). It keeps every stream of the main channel (`streamId`, `startedAt`, `endedAt`, `title`, `games`) with its last known VOD data, also after Twitch deleted the VOD. `vod.isAvailable` tells whether the VOD is still on Twitch; `vod.unavailableSince` is only included if it is not. Paging with `limit` and `before`, a single stream with `streamId` or `vodId` (VOD ID, takes precedence) ([twitch.md](twitch.md#stream-archive-1)). `games` lists the categories of the stream with the time they started, oldest first; after the stream they come from the VOD chapters ([twitch.md](twitch.md#game-properties)).
- Added the `VD3` error for an unknown stream id ([errors.md](errors.md)).
- Added `getStreamArchive(options?)`, `getArchivedStream(by, id)` (`by` is `"streamId"` or `"vodId"`) and the `TwitchArchivedStream`, `TwitchArchivedGame`, `TwitchArchivedVod` (narrowed by `isAvailable`) and `StreamArchiveOptions` types to the TS/JS client, and `get_stream_archive(limit=, before=)`, `get_archived_stream(by, id)` with the `TwitchArchivedStream`, `TwitchArchivedGame` and `TwitchArchivedVod` types to the Python client.
- Added the Python client to the docs ([client README](clients/Python/README.md)).

### Changed

- `GET /twitch/vods` now returns all VODs that are still on Twitch instead of only the newest 20. Only stream VODs (`type` `archive`) are included.

### Deprecated

- `GET /twitch/vods` and `GET /twitch/vod` are deprecated in favor of `GET /twitch/streams`. `getAllVods()`/`getVod(id)` of the TS/JS client and `get_all_vods()`/`get_vod(id)` of the Python client (with a `DeprecationWarning`) are deprecated too.

## [08.12.2026]

### Added

- Added `nextScheduleEntry` (always) and `currentScheduleEntry` (only while live) to `GET /twitch/stream`. Both are schedule entries like in the schedule endpoints, or `null` ([twitch.md](twitch.md#schedule-entries)).
- Added `currentScheduleEntry` and `nextScheduleEntry` to the `streamOnline` event, `nextScheduleEntry` and the offline channel settings (`title`, `game`, `language`, `tags`, `isMature`) to the `streamOffline` event, and `isLive`, `nextScheduleEntry` and `currentScheduleEntry` (only while live) to the `streamUpdate` event ([websocket.md](websocket.md#twitch-stream-events)).
- Added `currentScheduleEntry` and `nextScheduleEntry` to the stream types of the TS/JS client and the Python client.

### Changed

- `streamUpdate` is now also sent when `currentScheduleEntry` or `nextScheduleEntry` change, e.g. when the schedule is published or edited, or when the time of the next entry has passed.

## [21.11.2026]

### Added

- Added `segments` to schedule entries of all schedule endpoints and the `scheduleUpdate` event, e.g. `["MINIGAMES", "SKYRIM", "ART REVIEW"]` ([schedule.md](schedule.md#stream-segments)).
- Added `segments` to `ScheduleEntry` in the TS/JS client.

## [18.11.2026]

### Added

- Added `channel` (`id`, `name`, `displayName`, `profileImageUrl`) to `GET /twitch/stream`, both live and offline ([twitch.md](twitch.md#current-stream-status)).
- Added `channel` to the `streamOnline`, `streamUpdate`, `streamOffline` and `secretneuroaccountOnline` WebSocket events ([websocket.md](websocket.md#twitch-stream-events)).
- Added `channel.profileImageUrl` to the `streamRaidIncoming` and `streamRaidOutgoing` WebSocket events ([websocket.md](websocket.md#raid-events)).
- Added the `TwitchChannel` and `TwitchOfflineStreamData` types to the TS/JS client and updated the stream and raid event types.

### Changed

- `GET /twitch/stream` now also returns `title`, `game`, `language`, `tags` and `isMature` while offline. They reflect the current channel settings and are `null` until fetched for the first time.

## [15.11.2026]

### Added

- Added `scheduleLinkedStreamOnline`, `scheduleLinkedStreamUpdate` and `scheduleLinkedStreamOffline` WebSocket events for Twitch channels linked in schedule entries, e.g. `(on secretneuroaccount) Evil Stream` (`linkType: "on"`) or collab partners (`linkType: "collab"`). The online event has a `trigger` (`streamStart`, `fetch`, or `scheduleTime`, which is always sent at the scheduled time) and the offline event has a `reason` ([websocket.md](websocket.md#schedule-linked-stream-events)).
- Added the public `GET /twitch/scheduleLinkedStreams` endpoint with the currently watched channels ([twitch.md](twitch.md#schedule-linked-streams), [quickInfo.md](quickInfo.md)).
- Added `getScheduleLinkedStreams()` and `Utils` helpers for schedule-linked stream payloads to the TS/JS client: `isLinkTypeOn`/`isLinkTypeCollab`, `isTrigger*`, `isReason*`, `didLinkedStreamHappen` and `isLinkedStreamLive` ([client README](clients/TypeScript-JavaScript/README.md)).

## [13.11.2026]

### Added

- Added `getShopProducts(currency?)` and `getShopProduct(id, currency?)` to the TS/JS client and regenerated JavaScript/declarations.
- Added documentation for the authenticated `GET /shop/products` and `GET /shop/product?id=...` endpoints, including product details, availability notes, and optional currency conversion ([shop.md](shop.md)).
- Added shop endpoint references to the overview, quick reference, and authentication guide, plus the `SH1` and `SH2` errors ([README.md](README.md), [quickInfo.md](quickInfo.md), [needsAuth.md](needsAuth.md), [errors.md](errors.md)).
- Added the `shopProductsUpdate` WebSocket event and typed client support. Events contain the full catalog in original shop currencies when products change ([websocket.md](websocket.md), [client README](clients/TypeScript-JavaScript/README.md)).
- Shop REST responses use `{ data }` without response metadata or a product-level `currency` object. Prices identify their currency with `currencyCode`.
- Shop data updates every 30 seconds to 2 minutes; successful REST responses use a private 30-second cache.

## [09.11.2026]

### Updated

- Updated API domain from `neuro.appstun.net` to `neuroinfoapi.dev`

## [01.11.2026]

### Removed

- Turned off API v1 REST endpoints and the legacy `/api/ws` WebSocket, including `/api/ws/ticket`. They now return HTTP `410 Gone` (`AP5`) with a migration hint.
- `/api/info` now reports v1 as `removed`. Use `/api/v2` and `/api/v2/ws`; see the [migration guide](migrate.md).

## [19.10.2026]

### Changed

- Updated x-feed notes ([x-feed.md](x-feed.md))

## [03.09.2026]

__Big [NeuroInfoAPI-JS/TS-Client](clients/TypeScript-JavaScript/) Update (internally)__

### Added

- Added shared `apiBaseUrl` and `useTls` options, configurable request/connection timeouts, and a WebSocket `setApiToken()` alias.

### Changed

- Added the precise `TwitchStreamState` online/offline union while keeping `TwitchStreamData` compatible, and deprecated the transport-specific `baseUrl` options, protocols in `apiBaseUrl`, and `HttpClient.create()` factory in favor of the shared base settings, `websocketUrl`, and `new HttpClient()`.
- Clarified that the public documentation and TypeScript/JavaScript client cover their documented, supported endpoint sets rather than every internal server endpoint.

### Fixed

- Improved polling listener cleanup and WebSocket connection, reconnect, heartbeat, subscription, and lifecycle stability.
- Fixed ticket endpoint derivation and query handling for custom WebSocket URLs.
- Aligned schedule validation, rate-limit scope and error codes, cache durations, and the X-feed parameter list with the server contract.
- Corrected v1 subathon-year and WebSocket migration notes, documented all current WebSocket handshake failures and limits, and clarified the non-JSON schedule-image exception.

## [02.09.2026]

### Added

- Added `xFeedNewEntries`, which is only emitted for newly published X posts, replies, and retweets. `xFeedUpdate` remains as a deprecated compatibility event with the same payload ([websocket.md](websocket.md), [x-feed.md](x-feed.md)).

### Fixed

- Prevented old X feed entries from being broadcast again when they leave and later re-enter the rolling feed cache.
- Moved available reply target posts under `replyTo.post` instead of returning them as unrelated account-feed entries. Tweets and replies must be authored by the requested account; retweets must identify it under `retweetedBy`.

## [29.08.2026]

### Changed (breaking)

- Replaced the X Feed's Nitter-backed source with FxTwitter profile status lists. The endpoint now returns `{ data: XFeedEntry[] }` without source metadata, raw entries, placeholders, or reply-parent enrichment ([x-feed.md](x-feed.md)).
- Simplified `getXFeed(user)` and `xFeedUpdate` to use direct X URLs and the reduced entry shape ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [websocket.md](websocket.md)).
- Renamed X Feed errors to `RateLimit_XFeedMinute` (`RL10`) and `XFeed_NoFeedData` (`XF1`) ([errors.md](errors.md)).

## [26.08.2026]

### Added

- Added documentation for the authenticated `GET /x-feed?user=...` endpoint for `NeurosamaAI`, `EvilNeuroAI`, and `Vedal987`, including reply/retweet data, structured image/video media, and the public Nitter host placeholder metadata ([x-feed.md](x-feed.md), [quickInfo.md](quickInfo.md), [needsAuth.md](needsAuth.md), [errors.md](errors.md)).
- Added `getXFeed()` and its exported response types to the TypeScript/JavaScript client. Its optional third argument replaces the Nitter host placeholder automatically ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- Added the `xFeedUpdate` WebSocket event and typed client listener support. The WebSocket client's optional `nitterHost` property replaces Nitter host placeholders in event entries ([websocket.md](websocket.md), [client README](clients/TypeScript-JavaScript/README.md)).
- Reply entries can include best-effort FxTwitter parent post data under `replyTo.post`. RSS caching stays independent from enrichment, temporary failures use a retry cooldown, and FxTwitter caches are bounded.

### Changed

- Clarified that `scheduleUpdate` WebSocket events can contain past schedules and consumers must filter them by `year` and `week` ([websocket.md](websocket.md)).
- Hating X: 
  - Updated the X Feed API docs to reflect that it may stop working at any time due to Nitter legal issues ([x-feed.md](x-feed.md), [websocket.md](websocket.md)).
  - Updated the README to reflect that the X Feed API may not work ([README.md](README.md)).

## [22.07.2026]

### Added

- Added weekly schedule `imageUrl` values to API v2 REST responses, searches, and `scheduleUpdate` WebSocket events ([schedule.md](schedule.md), [websocket.md](websocket.md), [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- Added the public `GET /schedule/image` endpoint, which always redirects to the currently active image URL for a week ([schedule.md](schedule.md), [quickInfo.md](quickInfo.md), [needsAuth.md](needsAuth.md)).
- Grouped schedule helper functions under the exported `Utils` namespace in the TypeScript/JavaScript client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts), [client README](clients/TypeScript-JavaScript/README.md), [client migration guide](clients/TypeScript-JavaScript/migrate.md)).
- Consolidated duplicate REST and WebSocket payload definitions into shared client data types while retaining the previous names as deprecated aliases ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts), [client migration guide](clients/TypeScript-JavaScript/migrate.md)).

## [22.06.2026]

### Added

- Documented `subcountMilestones` on subathon REST responses and WebSocket `subathonUpdate` events ([subathon.md](subathon.md)).
- Added `subcountMilestones` and `SubathonSubcountMilestone` types to the TypeScript/JavaScript client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).

## [18.06.2026]

### Added

- Added schedule `status` field documentation (`auto_twitch`, `auto_discord`, `confirmed`) with overwrite rules ([schedule.md](schedule.md)).
- Added public documentation for API endpoints and the consistent `{ "data": ... }` response envelope ([README.md](README.md), [quickInfo.md](quickInfo.md), all endpoint docs).
- Added documentation for `GET /devstream/times` and `GET /api/info` ([schedule.md](schedule.md), [quickInfo.md](quickInfo.md)).
- Added v1 to v2 migration guide ([migrate.md](migrate.md)) and TypeScript/JavaScript client migration guide ([clients/TypeScript-JavaScript/migrate.md](clients/TypeScript-JavaScript/migrate.md)).
- Documented v1 sunset date (**2026-11-01**), `GET /api/info` version boot endpoint, and v1 REST deprecation headers (`Deprecation`, `Sunset`, `Link`) on `/api/v1/*` ([README.md](README.md), [migration guide](migrate.md), [errors.md](errors.md)).
- Added `AP2` method-not-allowed and `AP4` invalid query parameter error documentation ([errors.md](errors.md)).
- Documented unified REST error envelope with `code`, `message`, `timestamp`, and `path` ([errors.md](errors.md)).
- Added WebSocket ticket endpoint documentation for `GET /api/v2/ws/ticket` ([websocket.md](websocket.md), [quickInfo.md](quickInfo.md), [needsAuth.md](needsAuth.md)).

### Changed

- **API v2** is now the documented public API version. v1 has its own branch ([README.md](README.md), [quickInfo.md](quickInfo.md)).
- Documented schedule response `status` on REST endpoints and schedule search results ([schedule.md](schedule.md)).
- Added WebSocket endpoint `WSS /api/v2/ws` with `scheduleUpdate.status` ([websocket.md](websocket.md)).
- Updated public docs to use the v2 base URL `https://neuro.appstun.net/api/v2/` ([README.md](README.md), [quickInfo.md](quickInfo.md), [schedule.md](schedule.md), [twitch.md](twitch.md), [subathon.md](subathon.md), [blog.md](blog.md), [websocket.md](websocket.md)).
- Updated endpoint paths: `/subathon/current` → `/subathon`, `/blog/feed` → `/blog`, `/schedule/devstreamtimes` → `/devstream/times` ([subathon.md](subathon.md), [blog.md](blog.md), [schedule.md](schedule.md), [quickInfo.md](quickInfo.md)).
- Updated Twitch docs: `/twitch/vod` query parameter `streamId` → `id` ([twitch.md](twitch.md), [quickInfo.md](quickInfo.md)).
- Updated Subathon docs: `/subathon/years` always returns year-to-name mappings (`?detailed` removed) ([subathon.md](subathon.md), [quickInfo.md](quickInfo.md)).
- Updated all success response examples to use `{ "data": ... }` ([README.md](README.md), [schedule.md](schedule.md), [twitch.md](twitch.md), [subathon.md](subathon.md), [blog.md](blog.md)).
- REST errors include `timestamp` and `path` ([errors.md](errors.md)).
- TS-Client: default REST base URL `/api/v2`; `request()` unwraps `{ data: ... }` server responses ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- TS-Client: WebSocket default URL `/api/v2/ws`; `scheduleUpdate` uses `status` ([NeuroInfoAPI-Client](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts)).
- TS-Client: `getSchedule(week, year?)` argument order (week first); added `getDevstreamTimes()`; exported `isScheduleFinal()` helper ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- TS-Client: `BlogFeedData` typing fix - use `result.data.entries`, not `result.data.data.entries` ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts), [client migration guide](clients/TypeScript-JavaScript/migrate.md)).
- TS-Client: `getSubathonYears()` always returns year→name map; removed `detailed` parameter ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- TS-Client: `NeuroApiError` exposes optional `timestamp` and `path` from v2 error responses ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- TS-Client: replaced the external `ofetch` request dependency with the built-in fetch-based `HttpClient` ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- Updated TS/JS client docs and generated artifacts for v2 defaults and envelope unwrapping ([client README](clients/TypeScript-JavaScript/README.md), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).

## [29.05.2026]

### Changed

- Changed and removed nonsensical texts/info ([blog.md](blog.md), [schedule.md](schedule.md), [websocket.md](websocket.md))
- Updated `/twitch/stream check interval / cache from 20 econds to 10 seconds ([twitch.md](twitch.md))


## [28.05.2026]

### Added

- Added api version check on boot up to TS/JS client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))


## [10.05.2026]

### Changed

- Updated TypeScript/JavaScript client and restored WebSocket heartbeat support ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).


## [06.05.2026]

### Changed

- Switched the TypeScript/JavaScript client request layer to `ofetch` ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- Updated TypeScript/JavaScript client README for the new request dependency ([client README](clients/TypeScript-JavaScript/README.md)).


## [04.05.2026]

### Added

- Added Neuro-sama blog feed documentation ([blog.md](blog.md)).
- Added blog feed endpoint references to README, quick reference, authentication overview, and error docs ([README.md](README.md), [quickInfo.md](quickInfo.md), [needsAuth.md](needsAuth.md), [errors.md](errors.md)).
- Added blog feed support to the TypeScript/JavaScript client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts), [NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts)).
- Added WebSocket blog feed update documentation ([websocket.md](websocket.md)).

### Changed

- Updated schedule, quick reference, and WebSocket docs for blog feed integration ([schedule.md](schedule.md), [quickInfo.md](quickInfo.md), [websocket.md](websocket.md)).


## [21.04.2026]

### Changed

- Documented lightweight WebSocket `ping`/`pong` keepalive messages ([websocket.md](websocket.md), [quickInfo.md](quickInfo.md))
- Added client-side WebSocket heartbeat (`ping`/`pong`) to TS/JS client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))
- Fixed Twitch stream `startedAt` timestamp format in docs and TS/JS client type ([twitch.md](twitch.md); [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))


## [19.04.2026]

### Changed

- Corrected `/api/v1/twitch/vod` quick reference wording to clearly describe streamId-based lookup ([quickInfo.md](quickInfo.md))
- Updated error code of WebSocket handshake ([errors.md](errors.md))


## [13.04.2026]

### Changed

- Added `/schedule/weeks` documentation([schedule.md](schedule.md); [quickInfo.md](quickInfo.md); [needsAuth.md](needsAuth.md))
- Updated schedule cache note for `/schedule/latest` to 1 minute ([schedule.md](schedule.md))
- Updated `/subathon/years` docs for optional `?detailed` mode including response examples ([subathon.md](subathon.md); [quickInfo.md](quickInfo.md); [needsAuth.md](needsAuth.md))
- Updated TypeScript client signatures/types for `/schedule/weeks` and `/subathon/years` detailed mode ([clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))


## [29.03.2026]

### Added

- Added deepwiki badge to README ([README.md](README.md)) 

## [19.03.2026]

## Added

- Added deepwiki steer config ([.devin/wiki.json](.devin/wiki.json))

### Changed

- Fixed npm package name mispelling ([clients/README.md](clients/README.md); [clients/TypeScript-JavaScript/README.md](clients/TypeScript-JavaScript/README.md))

## [16.03.2026]

### Changed

- Corrected `/twitch/vod` docs: `streamId` is required; updated error status sections ([twitch.md](twitch.md); [quickInfo.md](quickInfo.md))
- Corrected `/subathon/current` success response to array format and clarified behavior ([subathon.md](subathon.md))
- Clarified effective page size behavior for `/schedule/search` `limit` parameter ([schedule.md](schedule.md))
- Added missing schedule search error codes `SC3` and `SC4` to error code reference ([errors.md](errors.md))
- Updated response format wording to reflect endpoint-specific success payloads ([README.md](README.md); [errors.md](errors.md))
- Added full WebSocket `invalid.reason` value list ([websocket.md](websocket.md))
- Synced TypeScript client VOD method to current API (`streamId` required, removed latest-VOD shortcut) ([clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [08.03.2026]

### Added

- Added `/schedule/search` endpoint docs & JS/TS client method ([schedule.md](schedule.md); [clients/README.md](clients/TypeScript-JavaScript/README.md); [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))
- Added new NPM package info to clients docs ([clients/README.md](clients/TypeScript-JavaScript/README.md))

### Changed

- Updated calendar week of oldest schedule in schedule docs ([schedule.md](schedule.md))

## [04.03.2026]

### Added

- Added WebSocket API docs for ticket flow, handshake auth, events, message format, and errors ([websocket.md](websocket.md))

### Changed

- Updated quick reference with WebSocket endpoints and event overview ([quickInfo.md](quickInfo.md))
- Updated authentication overview with WebSocket ticket/auth requirements ([needsAuth.md](needsAuth.md))
- Updated docs index with WebSocket API section ([README.md](README.md))
- Updated error documentation with WebSocket handshake/message error behavior ([errors.md](errors.md))
- TS-Client docs: Added WebSocket client usage and event list ([clients/README.md](clients/README.md))
- TS-Client: Moved client files to new "TypeScript-JavaScript" subfolder (changed structure) ([clients/README.md](clients/README.md); [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))
- Clients: Added Client as JS with type definitions and WebSocket support ([NeuroInfoAPI-Client.js](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.js), [NeuroInfoAPI-Client.d.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.d.ts))


## [19.02.2026]

### Changed

- Updated some descriptions & comments in the TS client ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [27.12.2025]

### Changed

- TS-Client: Fixed type of startedAt in TwitchStreamData interface ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [26.12.2025]

### Added

- TS-Client: Added forgotten method for subathon years endpoint([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## Changed

- TS-Client: Updated method descriptions ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [24.12.2025]

### Added

- TS-Client: Added better error handling ([clients/README.md](clients/README.md); [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))
- TS-Client: Added event system ([clients/README.md](clients/README.md); [NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [08.12.2025]

### Added

- Added 'hasActiveSubathon' as an get latest schedule property ([schedule.md](schedule.md))
- TS-Client: Added 'hasActiveSubathon' ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [07.12.2025]

### Added

- Added subathon year list endpoint docs ([subathon.md](subathon.md))

## [20.10.2025]

### Added

- Added 'canceled' as an day type value  ([schedule.md](schedule.md))
- TS-Client: Added 'canceled' to type ScheduleEntry ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [22.09.2025]

### Added

- Added Schedule response properties + isFinal property ([schedule.md](schedule.md))
- TS-Client: Added isFinal property to ScheduleResponse interface ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [17.09.2025]

### Added

- Added Changelog file ([CHANGELOG.md](CHANGELOG.md))

## [03.09.2025]

### Added

- Added Missing endpoint infos ([needsAuth.md](needsAuth.md); [schedule.md](schedule.md))
- Added Error testing docs ([errors.md](errors.md))

### Changed

- Updated schedule docs ([schedule.md](schedule.md))

## [20.08.2025]

### Added

- Added docs for new endpoint for devstream times ([quickInfo.md](quickInfo.md); [schedule.md](schedule.md))

### Removed

- Removed redundant text ([schedule.md](schedule.md); [subathon.md](subathon.md); [twitch.md](twitch.md))

## [18.08.2025]

### Changed

- Fixed examples ([twitch.md](twitch.md))
- TS-Client: Fixed typo ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [17.08.2025]

### Changed

- TS-Client: Made Axios Instance public ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts))

## [15.08.2025]

### Added

- Added TS client & docs ([NeuroInfoAPI-Client.ts](clients/TypeScript-JavaScript/NeuroInfoAPI-Client.ts); [clients/README.md](clients/README.md); [README.md](README.md))

