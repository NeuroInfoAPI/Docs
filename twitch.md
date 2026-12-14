**⤴️ Back to the [README](README.md)**

# Twitch API Documentation

## Endpoints

> [!NOTE]
> Video on Demand (VOD) and stream informations are fetched straight from the Twitch API but is stored in a cache. <br>
> The stream info updates every 10 seconds. Every stream is kept in the stream archive; its VOD data is updated about 1 minute after every stream end and every 6 hours.

### Current Stream Status

`GET https://neuroinfoapi.dev/api/v2/twitch/stream`

### Schedule-Linked Streams

`GET https://neuroinfoapi.dev/api/v2/twitch/scheduleLinkedStreams`

### Stream Archive

`GET https://neuroinfoapi.dev/api/v2/twitch/streams`

### All VODs (deprecated)

`GET https://neuroinfoapi.dev/api/v2/twitch/vods`

### Specific VOD (deprecated)

`GET https://neuroinfoapi.dev/api/v2/twitch/vod`

## Description

Access Twitch stream data, the stream archive and VOD information. Stream data is publicly available, while the stream archive and the VOD endpoints require authentication.

## Endpoints Details

### Current Stream Status

#### Endpoint

`GET https://neuroinfoapi.dev/api/v2/twitch/stream`

#### Description

Get current Twitch stream information. This is a public endpoint with the default anonymous v2 rate limit.

The response always contains the channel and its current settings. Stream-specific fields are only included while the channel is live.

| Field                                            | Live | Offline | Description                                                                                 |
| ------------------------------------------------ | :--: | :-----: | ------------------------------------------------------------------------------------------- |
| `isLive`                                         |  ✅  |   ✅    | Whether the channel is currently live                                                       |
| `channel`                                        |  ✅  |   ✅    | Main channel identity (see [Channel Object](#channel-object)), or `null`                    |
| `title`, `game`, `language`, `tags`, `isMature`  |  ✅  |   ✅    | Current channel settings, also updated while offline; `null` until fetched for the first time |
| `id`, `viewerCount`, `startedAt`, `thumbnailUrl` |  ✅  |   ❌    | Live stream data; omitted while offline                                                     |
| `currentScheduleEntry`                           |  ✅  |   ❌    | Schedule entry of the current stream, or `null`; omitted while offline                      |
| `nextScheduleEntry`                              |  ✅  |   ✅    | Next upcoming schedule entry, or `null`                                                     |

`isMature` is `true` if any content classification labels are set, the same as in channel updates.

##### Schedule Entries

`currentScheduleEntry` and `nextScheduleEntry` are schedule entries with the same shape as in `schedule` of the schedule endpoints (see [Schedule Entry Properties](schedule.md#schedule-entry-properties)). Only entries with `type` `normal` or `TBD` are used.

- `currentScheduleEntry` is the entry whose `time` is closest to `startedAt`, at most 3 hours away. It is `null` if no entry matches (e.g. an unscheduled stream). It is only included while live, so check `isLive` before accessing it.
- `nextScheduleEntry` is the first entry whose `time` is in the future, from the current or the next calendar week. While live, it is never the same entry as `currentScheduleEntry`, even if the stream started before its scheduled time. It is `null` if there is no upcoming entry, e.g. if no schedule is available, the known schedule has no upcoming entry left, or the schedule is outdated.

##### Channel Object

| Field             | Type             | Description                    |
| ----------------- | ---------------- | ------------------------------ |
| `id`              | `string`         | Twitch user ID                 |
| `name`            | `string`         | Login name                     |
| `displayName`     | `string`         | Display name                   |
| `profileImageUrl` | `string \| null` | Twitch avatar URL, if available |

> [!NOTE]
> `channel` is `null` until the first successful user lookup. User information is refreshed every 5 minutes. If a refresh of the user information or channel settings fails, the last known values are kept.

#### Parameters

None

#### Request Example

```http
GET https://neuroinfoapi.dev/api/v2/twitch/stream
```

#### Response Format

##### Success Response (200, live)

```json
{
  "data": {
    "isLive": true,
    "channel": {
      "id": "123456789",
      "name": "vedal987",
      "displayName": "Vedal987",
      "profileImageUrl": "https://static-cdn.jtvnw.net/jtv_user_pictures/example-profile_image-300x300.png"
    },
    "id": "331913732989",
    "title": "NEUROSLOP EVIL WASN'T BASED ENOUGH TO DO IT",
    "game": { "id": "509658", "name": "Just Chatting" },
    "language": "en",
    "tags": ["English", "Programming", "Chatting", "Singing", "Vtuber"],
    "isMature": false,
    "viewerCount": 5799,
    "startedAt": 1273638393734,
    "thumbnailUrl": "https://static-cdn.jtvnw.net/previews-ttv/live_user_vedal987-{width}x{height}.jpg",
    "currentScheduleEntry": {
      "day": 3,
      "time": 1273638000000,
      "message": "Neuro Stream",
      "type": "normal",
      "segments": ["MINIGAMES", "ART REVIEW"]
    },
    "nextScheduleEntry": {
      "day": 4,
      "time": 1273724400000,
      "message": "Evil Stream",
      "type": "normal",
      "segments": []
    }
  }
}
```

##### Success Response (200, offline)

```json
{
  "data": {
    "isLive": false,
    "channel": {
      "id": "123456789",
      "name": "vedal987",
      "displayName": "Vedal987",
      "profileImageUrl": "https://static-cdn.jtvnw.net/jtv_user_pictures/example-profile_image-300x300.png"
    },
    "title": "Next stream title",
    "game": { "id": "509658", "name": "Just Chatting" },
    "language": "en",
    "tags": ["English", "Vtuber"],
    "isMature": false,
    "nextScheduleEntry": {
      "day": 4,
      "time": 1273724400000,
      "message": "Evil Stream",
      "type": "normal",
      "segments": []
    }
  }
}
```

### Schedule-Linked Streams

#### Endpoint

`GET https://neuroinfoapi.dev/api/v2/twitch/scheduleLinkedStreams`

#### Description

Lists the Twitch channels that are watched right now because a schedule entry links them, either explicitly (`(on [secretneuroaccount](<https://twitch.tv/secretneuroaccount>)) Evil Stream`, `linkType: "on"`) or as a collab partner (`w/ [Filian](<https://twitch.tv/filian>)`, `linkType: "collab"`). A channel is watched from 3 hours before the scheduled time until its stream has ended. This is a public endpoint with the default anonymous v2 rate limit. Changes are sent as `scheduleLinkedStream*` [WebSocket events](websocket.md#schedule-linked-stream-events).

Each entry contains:

| Field           | Description                                                                                                  |
| --------------- | ------------------------------------------------------------------------------------------------------------ |
| `status`        | `live` or `waiting`                                                                                          |
| `channel`       | Identity of the linked channel (see [Channel Object](#channel-object))                                       |
| `linkType`      | `on` or `collab`                                                                                             |
| `scheduleEntry` | The schedule entry that links the channel                                                                    |
| `stream`        | Live stream fields from [Current Stream Status](#current-stream-status), or `{ "isLive": false }` while waiting |

The list is empty when no linked entry is near.

#### Parameters

None

#### Request Example

```http
GET https://neuroinfoapi.dev/api/v2/twitch/scheduleLinkedStreams
```

#### Response Format

##### Success Response (200)

```json
{
  "data": [
    {
      "status": "live",
      "channel": { "id": "1234567890", "name": "secretneuroaccount", "displayName": "secretneuroaccount", "profileImageUrl": "https://static-cdn.jtvnw.net/jtv_user_pictures/example-profile_image-300x300.png" },
      "linkType": "on",
      "scheduleEntry": {
        "day": 3,
        "time": 1793210400000,
        "message": "(on [secretneuroaccount](<https://twitch.tv/secretneuroaccount>)) Evil Stream",
        "type": "normal"
      },
      "stream": {
        "isLive": true,
        "id": "331913732989",
        "title": "Evil Stream",
        "game": { "id": "509658", "name": "Just Chatting" },
        "language": "en",
        "tags": ["English", "Vtuber"],
        "isMature": false,
        "viewerCount": 5799,
        "startedAt": 1793210412000,
        "thumbnailUrl": "https://static-cdn.jtvnw.net/previews-ttv/live_user_secretneuroaccount-{width}x{height}.jpg"
      }
    }
  ]
}
```

### Stream Archive

#### Endpoint

`GET https://neuroinfoapi.dev/api/v2/twitch/streams`

#### Description

Get the streams of the main channel, newest first. Every stream is recorded when it starts and stays in the archive, including its VOD data after Twitch deleted the VOD. Streams that ran while the API was offline are added from their VOD.

#### Authentication

**Required** - Valid API token must be provided in Authorization header.

#### Parameters

| Parameter  | Type   | Required | Description                                                                                                  |
| ---------- | ------ | -------- | ------------------------------------------------------------------------------------------------------------ |
| `streamId` | string | No       | Twitch stream ID; returns only this stream (as an object). `limit` and `before` are ignored                  |
| `vodId`    | string | No       | Twitch VOD ID (e.g. from `twitch.tv/videos/<vodId>`); like `streamId`, but finds the stream by its VOD. Takes precedence over `streamId` |
| `limit`    | number | No       | Number of streams, 1-100 (default `25`)                                                                      |
| `before`   | number | No       | Only streams with `startedAt` before this Unix timestamp in ms (exclusive)                                   |

To get the next page, pass the `startedAt` of the last stream as `before`. A page with fewer than `limit` streams is the last one.

#### Stream Properties

| Field       | Type             | Description                                                                                            |
| ----------- | ---------------- | ------------------------------------------------------------------------------------------------------ |
| `streamId`  | `string`         | Twitch stream ID                                                                                       |
| `startedAt` | `number`         | Start of the stream (Unix timestamp in ms)                                                             |
| `endedAt`   | `number \| null` | End of the stream (Unix timestamp in ms); `null` while the stream is live, or if the end is unknown    |
| `title`     | `string`         | Last title of the stream                                                                               |
| `games`     | `object[]`       | Categories of the stream, oldest first (see [Game Properties](#game-properties)); the last one is the current/final category. Can be empty if unknown |
| `vod`       | `object \| null` | Last known VOD data (see [VOD Properties](#vod-properties)); `null` if no VOD is known (yet)           |

Streams that were added from their VOD use the VOD's creation time as `startedAt` and its duration for `endedAt`, so they can be a few seconds off.

##### Game Properties

| Field       | Type     | Description                                                                                  |
| ----------- | -------- | -------------------------------------------------------------------------------------------- |
| `id`        | `string` | Twitch category ID                                                                           |
| `name`      | `string` | Category name                                                                                |
| `startedAt` | `number` | When the stream switched to this category (Unix timestamp in ms); it lasts until the next one starts or the stream ends |

While the stream is live, category changes are added as they happen. After the stream, `games` is replaced once with the chapters of the VOD (the ones you can jump to on Twitch), as long as they match the categories seen live. They have exact times and also cover parts the API missed, e.g. because of a restart. Streams that were added from their VOD get their categories this way too.

##### VOD Properties

`vod` has the same fields as the objects of [All VODs](#all-vods-deprecated-1), plus:

| Field              | Type      | Description                                                                                                 |
| ------------------ | --------- | ----------------------------------------------------------------------------------------------------------- |
| `isAvailable`      | `boolean` | Whether the VOD is still on Twitch. If `false`, `url` and `thumbnailUrl` no longer work                     |
| `unavailableSince` | `number`  | When the VOD was first missing on Twitch (Unix timestamp in ms); only included if `isAvailable` is `false`  |

All other VOD fields (e.g. `viewCount`, `duration`) are the last state seen on Twitch.

#### Request Example

```http
GET https://neuroinfoapi.dev/api/v2/twitch/streams?limit=2
Authorization: Bearer YOUR_API_TOKEN
```

#### Response Format

##### Success Response (200)

```json
{
  "data": [
    {
      "streamId": "318593799396",
      "startedAt": 1796670007000,
      "endedAt": 1796678560000,
      "title": "local tutel forgets to title his dev stream <--",
      "games": [
        { "id": "509658", "name": "Just Chatting", "startedAt": 1796670007000 },
        { "id": "1469308723", "name": "Software and Game Development", "startedAt": 1796671207000 }
      ],
      "vod": {
        "id": "2952188930",
        "streamId": "318593799396",
        "title": "local tutel forgets to title his dev stream <--",
        "url": "https://www.twitch.tv/videos/2952188930",
        "viewable": "public",
        "type": "archive",
        "language": "en",
        "duration": "2h22m33s",
        "viewCount": 110404,
        "createdAt": 1796670012000,
        "publishedAt": 1796670012000,
        "thumbnailUrl": "https://static-cdn.jtvnw.net/cf_vods/d3stzm2eumvgb4/61b93b2cc92537a5353a_vedal987_318593799396_1796670007//thumb/thumb0-%{width}x%{height}.jpg",
        "isAvailable": true
      }
    },
    {
      "streamId": "323888365817",
      "startedAt": 1753812006000,
      "endedAt": 1753820486000,
      "title": "My First Livestream - Neuro-sama",
      "games": [],
      "vod": {
        "id": "2525705075",
        "streamId": "323888365817",
        "title": "My First Livestream - Neuro-sama",
        "url": "https://www.twitch.tv/videos/2525705075",
        "viewable": "public",
        "type": "archive",
        "language": "en",
        "duration": "2h21m20s",
        "viewCount": 80346,
        "createdAt": 1753812006000,
        "publishedAt": 1753812006000,
        "thumbnailUrl": "https://static-cdn.jtvnw.net/cf_vods/d3fi1amfgojobc/392eb4c5d5a13379e26f_vedal987_323888365817_1753812000//thumb/thumb0-%{width}x%{height}.jpg",
        "isAvailable": false,
        "unavailableSince": 1759000000000
      }
    }
  ]
}
```

With `streamId` or `vodId`, `data` is a single stream object. An empty page returns `"data": []`.

### All VODs (deprecated)

> [!WARNING]
> Deprecated, use the [Stream Archive](#stream-archive-1) instead. This endpoint stays unchanged until API v3. Responses contain the `Deprecation: true` header.

#### Endpoint

`GET https://neuroinfoapi.dev/api/v2/twitch/vods`

#### Description

Get all VODs that are still on Twitch, newest first. Only stream VODs (`type` `archive`) are included.

#### Authentication

**Required** - Valid API token must be provided in Authorization header.

#### Parameters

None

#### Request Example

```http
GET https://neuroinfoapi.dev/api/v2/twitch/vods
Authorization: Bearer YOUR_API_TOKEN
```

#### Response Format

##### Success Response (200)

```json
{
  "data": [
    {
      "id": "2525705075",
      "streamId": "323888365817",
      "title": "My First Livestream - Neuro-sama",
      "url": "https://www.twitch.tv/videos/2525705075",
      "viewable": "public",
      "type": "archive",
      "language": "en",
      "duration": "2h21m20s",
      "viewCount": 80346,
      "createdAt": 1753812006000,
      "publishedAt": 1753812006000,
      "thumbnailUrl": "https://static-cdn.jtvnw.net/cf_vods/d3fi1amfgojobc/392eb4c5d5a13379e26f_vedal987_323888365817_1753812000//thumb/thumb0-%{width}x%{height}.jpg"
    }
  ]
}
```

### Specific VOD (deprecated)

> [!WARNING]
> Deprecated, use the [Stream Archive](#stream-archive-1) with `streamId` instead. This endpoint stays unchanged until API v3. Responses contain the `Deprecation: true` header.

#### Endpoint

`GET https://neuroinfoapi.dev/api/v2/twitch/vod`

#### Description

Get a specific VOD by stream ID, as long as it is still on Twitch.

#### Authentication

**Required** - Valid API token must be provided in Authorization header.

#### Parameters

| Parameter | Type   | Required | Description                   |
| --------- | ------ | -------- | ----------------------------- |
| `id`      | string | Yes      | Twitch stream ID (not VOD ID) |

#### Request Example

```http
GET https://neuroinfoapi.dev/api/v2/twitch/vod?id=123456789
Authorization: Bearer YOUR_API_TOKEN
```

#### Response Format

##### Success Response (200)

```json
{
  "data": {
    "id": "2540872425",
    "streamId": "331632543357",
    "title": "neuro saves the life of a fellow AI surely #ad #WhispersfromtheStar",
    "url": "https://www.twitch.tv/videos/2540872425",
    "viewable": "public",
    "type": "archive",
    "language": "en",
    "duration": "2h42m10s",
    "viewCount": 80127,
    "createdAt": 1755280804000,
    "publishedAt": 1755280804000,
    "thumbnailUrl": "https://static-cdn.jtvnw.net/cf_vods/d1m7jfoe9zdc1j/9e7139b8218481657297_vedal987_331632543357_1755280798//thumb/thumb0-%{width}x%{height}.jpg"
  }
}
```

## Error Responses

### No VODs Found (404)

```json
{
  "error": {
    "code": "VD2",
    "message": "No vods found in the database.",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vods"
  }
}
```

### No Specific VOD Found (404)

```json
{
  "error": {
    "code": "VD1",
    "message": "No vod found with the given stream id.",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vod"
  }
}
```

### No Archived Stream Found (404)

```json
{
  "error": {
    "code": "VD3",
    "message": "No archived stream found with the given stream or VOD id.",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/streams"
  }
}
```

### Missing id Parameter (400)

```json
{
  "error": {
    "code": "AP4",
    "message": "Invalid query parameters",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vod"
  }
}
```

### Authentication Required (401)

```json
{
  "error": {
    "code": "AU9",
    "message": "Missing or invalid authorization header. Use: Authorization: Bearer YOUR_TOKEN",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vods"
  }
}
```

### Invalid Token (401)

```json
{
  "error": {
    "code": "AU11",
    "message": "Invalid or expired API token",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vods"
  }
}
```

### Rate Limit Exceeded (429)

```json
{
  "error": {
    "code": "RL4",
    "message": "Rate limit exceeded: Maximum 100 requests per minute",
    "timestamp": 1717516800000,
    "path": "/api/v2/twitch/vods"
  }
}
```

## Other Notes

- Stream responses use `Cache-Control: public, max-age=5`; the underlying stream state is normally refreshed every 10 seconds
- VOD data is cached for 15 minutes (all VODs) to 1 hour (specific VOD)
- All Twitch endpoints have rate limiting applied; VOD endpoints require valid API authentication

