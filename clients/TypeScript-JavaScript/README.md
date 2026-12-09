**⤴️ Back to the [Clients README](../README.md)**

# TypeScript/JavaScript Client

A TypeScript client with proper type definitions for its supported NeuroInfoAPI endpoints.

> [!NOTE]
> The client defaults to `https://neuroinfoapi.dev/api/v2` and unwraps API responses automatically.  
> Upgrading from v1? See the **[client migration guide](migrate.md)**.

**The client is also available as an NPM package: [`neuroinfoapi-client`](https://www.npmjs.com/package/neuroinfoapi-client)** 

**File:** [`NeuroInfoAPI-Client.ts`](NeuroInfoAPI-Client.ts)

<br>

> [!NOTE]
> JavaScript is already prebuilt in this folder (`NeuroInfoAPI-Client.js`). You do not need to convert the TypeScript file yourself. 

### Features

- 🔒 **Authentication Support** - Automatic Bearer token handling
- 📝 **Full TypeScript Support** - Complete type definitions for all API responses
- ⏱️ **Timeout Protection** - 10-second request timeout by default
- ✅ **Type-Safe Error Handling** - Result pattern with `{ data, error }` return type
- 📦 **Response Unwrapping** - Automatically unwraps `{ data: ... }` API responses
- 📰 **Blog Feed Support** - Fetch parsed or raw blog feed data
- 🐦 **X Feed Support** - Fetch typed posts, replies, retweets, and response metadata
- ~~📡 **Event System** - `NeuroInfoApiEventer` for "real-time" updates~~ (deprecated)
- ⚡ **WebSocket Client** - `NeuroInfoApiWebsocketClient` for true real-time updates with auto reconnect

### Requirements

The client uses a bundled lightweight `HttpClient` built on the standard `fetch`, `AbortController`, `URL`, and `WebSocket` Web APIs. No external HTTP package is required.

Works in browser projects too (Vite/Webpack/Rollup/etc.). For direct browser ESM imports, import the prebuilt JavaScript file with its extension:

```typescript
import { NeuroInfoApiClient } from "./NeuroInfoAPI-Client.js";
```

Node.js usage requires a runtime with global `fetch` and `WebSocket` support for the WebSocket client. If your Node.js version does not provide global `WebSocket`, use a browser/bundler runtime or provide a compatible global before connecting.

### Quick Start

Use the file that matches your project setup:

- TypeScript: `NeuroInfoAPI-Client.ts`
- JavaScript: `NeuroInfoAPI-Client.js`

```typescript
import { NeuroInfoApiClient } from "./NeuroInfoAPI-Client";

const client = new NeuroInfoApiClient();

// For endpoints requiring authentication
client.setApiToken("your-api-token-here");
```

### Browser Usage

```typescript
import { NeuroInfoApiClient, NeuroInfoApiWebsocketClient } from "./NeuroInfoAPI-Client";

const client = new NeuroInfoApiClient();
client.setApiToken("your-api-token-here");

// Browser-safe default uses ticket auth (no token in WS URL)
const wsClient = new NeuroInfoApiWebsocketClient("your-api-token-here");
await wsClient.connect();
```

> [!NOTE]
> For browsers, keep `authMethod` as the default (`"ticket"`). `"header"` auth is runtime-dependent and mainly intended for Node.js environments.

### Error Handling

All client methods return a result object with either `data` or `error`:

```typescript
const { data, error } = await client.getCurrentStream();

if (error) {
  // NeuroApiError: code, message, status, timestamp, path
  console.log(`Error ${error.code}: ${error.message}`);
  if (error.path) console.log(`At ${error.path} (${error.timestamp})`);
  return;
}

// TypeScript knows data is TwitchStreamState here
if (!data.isLive) {
  console.log("The stream is offline");
  return;
}

console.log(data.title);
```

### Blog Feed

`getBlogFeed()` requires an API token. Use `getBlogFeed()` for parsed sections or `getBlogFeed(true)` for raw HTML content.

```typescript
client.setApiToken("your-api-token-here");

const parsedFeed = await client.getBlogFeed();
const rawFeed = await client.getBlogFeed(true);

if (parsedFeed.data) {
  console.log(parsedFeed.data.entries[0]?.content);
}

if (rawFeed.data) {
  console.log(rawFeed.data.entries[0]?.rawContent);
}
```

### X Feed

`getXFeed()` requires an API token and accepts one of the three supported account names.

```typescript
client.setApiToken("your-api-token-here");

const feed = await client.getXFeed("NeurosamaAI");

if (feed.data) {
  console.log(feed.data[0]?.type, feed.data[0]?.url);
}
```

The supported account names are exported as the `XFeedAccount` type. Replies contain their target under `replyTo` with `username`, `statusId`, `url`, and optional parent status data under `post`.

### Schedule Status

Schedule responses include a `status` field:

- `confirmed` - final, manually confirmed
- `auto_discord` - auto-collected from the Discord schedule channel
- `auto_twitch` - auto-collected or fetched from Twitch

Schedule helpers are available through the exported `Utils` namespace.

```typescript
import { Utils } from "./NeuroInfoAPI-Client";

const { data } = await client.getLatestSchedule();
if (data && !Utils.isScheduleFinal(data.status)) {
  console.log("Schedule may still change");
}
```

### Stream Segments

Since week 43 2026 schedule entries of regular streams list their `segments` (e.g. `MINIGAMES · SKYRIM · ART REVIEW`).

```typescript
const { data } = await client.getSchedule(47, 2026);
for (const entry of data?.schedule ?? []) {
  if (entry.segments.length) console.log(entry.message, entry.segments.join(" · "));
}
```

### Schedule Search Pagination

Use `getScheduleSearch` to search schedule entries and continue with `nextCursor`.
Optional filter: `type` (`normal`, `offline`, `canceled`, `TBD`, `unknown`).

> [!IMPORTANT]
> `/schedule/search` uses two limits: `6 requests/minute` and `2 requests/10 seconds` per authenticated Twitch account.
> Pagination can continue immediately, but avoid tight loops.

```typescript
const firstPage = await client.getScheduleSearch("karaoke", { limit: 5, sort: "desc", type: "normal" });
if (firstPage.error) {
  console.error(firstPage.error.code, firstPage.error.message);
} else {
  console.log("matches:", firstPage.data.results.length);

  if (firstPage.data.nextCursor) {
    const secondPage = await client.getScheduleSearch("karaoke", {
      limit: 5,
      sort: "desc",
      cursor: firstPage.data.nextCursor,
    });
    console.log("next page:", secondPage.data?.results.length ?? 0);
  }
}
```

### Event System (deprecated)

> [!IMPORTANT]
> The `NeuroInfoApiEventer` is now deprecated in favor of the more robust `NeuroInfoApiWebsocketClient`.<br>
> The WebSocket client provides true real-time updates with lower latency and better reliability. However, the eventer is still available for use if you prefer a simpler polling-based approach.

Use `NeuroInfoApiEventer` to listen for "real-time" updates:

```typescript
import { NeuroInfoApiEventer } from "./NeuroInfoAPI-Client";

const eventer = new NeuroInfoApiEventer();
eventer.setApiToken("your-api-token-here");

// Listen for stream going live
eventer.on("streamOnline", (stream) => {
  console.log(`${stream.title} is now live!`);
});

// With optional error handler
eventer.on(
  "scheduleUpdate",
  (schedule) => console.log(`New schedule for week ${schedule.week}`),
  (error) => console.log(`Failed to fetch schedule: ${error.code}`)
);

// Start polling (default: every 60 seconds, minimum: 10 seconds)
eventer.fetchInterval = 30000; // 30 seconds
eventer.startEventLoop();
```

**Available Events:**
| Event                | Description                         |
| -------------------- | ----------------------------------- |
| `streamOnline`       | Stream went live                    |
| `streamOffline`      | Stream went offline                 |
| `streamUpdate`       | Any stream data changed             |
| `scheduleUpdate`     | Schedule was updated                |
| `subathonUpdate`     | Subathon data changed               |
| `subathonGoalUpdate` | A subathon goal was reached/updated |

### WebSocket Client

Use `NeuroInfoApiWebsocketClient` for low-latency, push-based updates:

```typescript
import { NeuroInfoApiWebsocketClient } from "./NeuroInfoAPI-Client";

const wsClient = new NeuroInfoApiWebsocketClient("your-api-token-here");

wsClient.on("_connected", (sessionId) => {
  console.log("Connected with session:", sessionId);
});

wsClient.on("_eventAdded", (eventType) => {
  console.log("Subscribed:", eventType);
});

wsClient.on("_eventRemoved", (eventType) => {
  console.log("Unsubscribed:", eventType);
});

wsClient.on("streamOnline", (stream) => {
  console.log("Stream online:", stream.title);
});

wsClient.on("xFeedNewEntries", (feed) => {
  console.log(feed.user, feed.entries[0]?.url);
});

await wsClient.connect();
```

**Available WebSocket Events:**

| Event                      | Description                                                      |
| -------------------------- | ---------------------------------------------------------------- |
| `streamOnline`             | Stream went live                                                 |
| `streamOffline`            | Stream went offline                                              |
| `streamUpdate`             | Stream metadata or schedule entries changed                      |
| `secretneuroaccountOnline` | Special alert: secretneuroaccount is live                        |
| `scheduleLinkedStreamOnline`  | A channel linked in the schedule went live or its time came  |
| `scheduleLinkedStreamUpdate`  | Metadata of a schedule-linked stream changed                 |
| `scheduleLinkedStreamOffline` | A schedule-linked stream ended (see `reason`)                |
| `streamRaidIncoming`       | Incoming raid event                                              |
| `streamRaidOutgoing`       | Outgoing raid event                                              |
| `shopProductsUpdate`       | Shop products changed; includes the full current catalog         |
| `blogFeedUpdate`           | Blog feed changed; includes changed/new entries only             |
| `xFeedNewEntries`          | New X entries; includes account and newly published entries only |
| `xFeedUpdate`              | Deprecated alias emitted together with `xFeedNewEntries`         |
| `scheduleUpdate`           | Weekly schedule changed                                          |
| `subathonUpdate`           | Subathon state changed                                           |
| `subathonGoalUpdate`       | Subathon goal changed                                            |

`secretneuroaccountOnline` sends the same payload shape as `streamOnline` without the schedule entry fields (`currentScheduleEntry`, `nextScheduleEntry`), and is emitted specifically when the Twitch account `secretneuroaccount` goes live.

The `scheduleLinkedStream*` events cover Twitch channels linked in schedule entries, e.g. `(on secretneuroaccount) Evil Stream` (`linkType: "on"`) or collab partners (`linkType: "collab"`). Their payloads contain `channel`, `linkType`, `scheduleEntry` and `stream`; see the [WebSocket docs](../../websocket.md#schedule-linked-stream-events). `client.getScheduleLinkedStreams()` returns the channels watched right now.

`Utils` also has helpers for these payloads: `isLinkTypeOn`/`isLinkTypeCollab`, `isTriggerStreamStart`/`isTriggerFetch`/`isTriggerScheduleTime`, `isReasonStreamEnd`/`isReasonNoShow`/`isReasonScheduleRemoved`/`isReasonTimeout`, `didLinkedStreamHappen` (`streamEnd` or `timeout`) and `isLinkedStreamLive`, which also narrows `stream` to the live data.

```typescript
wsClient.on("scheduleLinkedStreamOnline", (data) => {
  if (Utils.isTriggerScheduleTime(data) && !Utils.isLinkedStreamLive(data)) return; // scheduled time reached, but not live yet
  if (Utils.isLinkedStreamLive(data)) console.log(`${data.channel.displayName} is live: ${data.stream.title}`);
});

wsClient.on("scheduleLinkedStreamOffline", (data) => {
  if (Utils.isReasonNoShow(data)) console.log(`${data.channel.displayName} did not stream`);
});
```

> [!NOTE]
> By default, the WebSocket client uses ticket-based authentication (`GET /api/v2/ws/ticket`) before connecting. This avoids putting API tokens into URL query parameters.
> Concurrent `connect()` calls are safe and share the same connection attempt. Calling `setToken()` or `setApiToken()` while connecting or connected cleanly replaces the active attempt. `disconnect()` immediately cancels pending ticket or handshake work. Connection setup times out after 15 seconds by default and can be configured with `connectTimeoutMs` (minimum 1000).
> `isConnected` becomes true after the welcome message was received. Event subscriptions registered during connection setup are sent once the session is ready.
> `apiBaseUrl` should not include a protocol; `useTls` selects HTTPS/WSS or HTTP/WS for both clients. HTTP(S)/WS(S) protocols are accepted temporarily for compatibility, but this support is deprecated and will be removed in a future major version. A full `websocketUrl` override preserves its existing query parameters when the ticket is added.

---

Need help or found a bug? Feel free to [open an issue](../../../issues) or start a [discussion](../../../discussions)!
