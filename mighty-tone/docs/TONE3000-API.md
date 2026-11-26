# TONE3000 API Reference

**Base URL:** `https://www.tone3000.com/api/v1/`  
**Format:** JSON (application/json) for all catalog endpoints; raw binary (octet-stream or JSON NAM file) for model downloads.  
**Auth:** OAuth 2.0 PKCE — Bearer token required on all endpoints except `/oauth/authorize` and `/oauth/token`.

---

## Authentication — OAuth 2.0 PKCE

TONE3000 uses the Authorization Code + PKCE flow. The client must use a **publishable** client ID (prefix `t3k_pub_`). Secret keys must never be embedded in mobile apps.

### 1. Authorization URL

Open this in a WebView (never a plain system browser — it must be in-app to intercept the redirect).

```
GET https://www.tone3000.com/api/v1/oauth/authorize
```

| Query Parameter      | Type   | Required | Notes                                      |
|----------------------|--------|----------|--------------------------------------------|
| `client_id`          | string | ✓        | Must start with `t3k_pub_`                |
| `redirect_uri`       | string | ✓        | App custom scheme, e.g. `myapp://callback` |
| `response_type`      | string | ✓        | Always `code`                              |
| `code_challenge`     | string | ✓        | Base64Url(SHA-256(verifier)), no padding   |
| `code_challenge_method` | string | ✓   | Always `S256`                              |
| `state`              | string | ✓        | Random CSRF token (32 random bytes, Base64Url) |
| `prompt`             | string | ✓        | `select_tone` to show tone picker inside the flow |
| `architecture`       | string | ✓        | `2` = NAM A2 / A2 Lite                    |
| `format`             | string | ✓        | `nam`                                      |
| `preview`            | string | —        | `false` = hide preview player              |
| `menubar`            | string | —        | `true` = show navigation menu              |

**Redirect callback query parameters** (when user completes flow):

| Parameter   | Type   | Notes                                                  |
|-------------|--------|--------------------------------------------------------|
| `state`     | string | Must match the state sent in the request (CSRF check)  |
| `code`      | string | One-time authorization code (present if not canceled)  |
| `tone_id`   | string | Integer ID of selected tone (present if `prompt=select_tone` and not canceled) |
| `canceled`  | string | `"true"` if the user dismissed without selecting       |
| `error`     | string | Error code if authorization was declined               |

**Security:** Validate `state` matches, check for `error`, ensure no duplicate query parameters (`queryParametersAll` values must all have length 1), never reuse a consumed code.

---

### 2. Token Exchange

Exchange the authorization code for tokens.

```
POST https://www.tone3000.com/api/v1/oauth/token
Content-Type: application/x-www-form-urlencoded
```

**Request body** (authorization code grant):

| Field           | Value                          |
|-----------------|-------------------------------|
| `grant_type`    | `authorization_code`           |
| `code`          | Authorization code from callback |
| `code_verifier` | Original PKCE verifier string  |
| `redirect_uri`  | Same URI used in /authorize    |
| `client_id`     | Publishable client ID          |

**Request body** (refresh token grant):

| Field           | Value             |
|-----------------|-------------------|
| `grant_type`    | `refresh_token`   |
| `refresh_token` | Current refresh token |
| `client_id`     | Publishable client ID |

**Response** (200 OK):

```json
{
  "access_token": "eyJ…",
  "refresh_token": "eyJ…",
  "token_type": "bearer",
  "expires_in": 3600
}
```

| Field           | Type    | Notes                                          |
|-----------------|---------|------------------------------------------------|
| `access_token`  | string  | Bearer token for all catalog/download calls    |
| `refresh_token` | string  | Rotate by calling `/oauth/token` with `refresh_token` grant |
| `token_type`    | string  | Always `"bearer"` (case-insensitive)           |
| `expires_in`    | integer | Seconds until `access_token` expires           |

**Error responses:** 400 (bad grant), 401 (invalid/expired refresh token). On 400 or 401 during refresh, the session is dead — require the user to sign in again.

**Proactive refresh:** Refresh when less than 60 seconds remain. Parallel requests share one in-flight refresh; a superseded sign-in attempt is discarded.

---

## Rate Limits

| Scope           | Limit              | Notes                                                     |
|-----------------|--------------------|-----------------------------------------------------------|
| Overall         | 100 req / min      | Applies to all authenticated endpoints                    |
| Search (`/tones/search`, `/makes`, `/tags`) | Tighter — exact quota not published | Back off aggressively; always honour `Retry-After` |

**Retry-After:** When the server returns `429 Too Many Requests` it MAY include a `Retry-After` header containing the number of seconds to wait before retrying. The client MUST respect this value. If the header is absent, default to a 5-second back-off. Cap total delay at 30 s per attempt to avoid blocking the UI.

The `Tone3000Client` retries automatically on 429 for the search, makes, and tags endpoints (up to 2 retries with Retry-After). Catalog feed endpoints (`/tones/trending`, `/tones/latest`, etc.) do not retry automatically.

---

## Catalog Endpoints

All catalog endpoints require `Authorization: Bearer <access_token>`.

---

### Search Tones (server-side)

```
GET /api/v1/tones/search
Authorization: Bearer <access_token>
```

The primary discovery endpoint used by `Tone3000Client.searchTones()`. Always pass `architecture=2` to restrict results to A2 / A2 Lite captures.

**Query parameters:**

| Parameter       | Type    | Default                | Notes                                                    |
|-----------------|---------|------------------------|----------------------------------------------------------|
| `query`         | string  | —                      | Free-text search (title, creator name, tags)             |
| `makes`         | string  | —                      | Comma-separated canonical make slugs, e.g. `marshall,fender` |
| `tags`          | string  | —                      | Comma-separated tag slugs, e.g. `clean,crunch`           |
| `gears`         | string  | —                      | Underscore-separated gear-type strings, e.g. `amp_amp-cab` (see Gear Types) |
| `architecture`  | string  | —                      | **Always pass `2`** to restrict to A2 / A2 Lite          |
| `sort`          | string  | `downloads-all-time`   | Sort order. Options: `downloads-all-time`, `created-at`, `rating` |
| `page`          | integer | `1`                    | 1-indexed, max 100                                       |

**Response** (200 OK): same schema as `/tones/{collection}` — `{data[], page, total_pages, total_count}`.

**Rate-limit note:** This endpoint is more tightly rate-limited than the catalog feed. The client retries on 429 up to 2 times, honouring `Retry-After`.

**A2-Lite compatibility:** Passing `architecture=2` server-side is the primary filter. After downloading a model, the client performs a strict local check: the NAM JSON must contain exactly **1871 weights** (§4.1 binary slot spec). Models failing this check are rejected. TONE3000 tone IDs that have passed the local weight check are cached in `NamLibraryState.compatibleIds` to avoid re-downloading for revalidation.

---

### Resolve Makes

```
GET /api/v1/makes
Authorization: Bearer <access_token>
```

Used by the AI planning step to resolve a colloquial amp-maker name (e.g. `"dumble"`) to a canonical make slug before constructing a `searchTones` `makes=` filter.

**Query parameters:**

| Parameter | Type   | Notes                                |
|-----------|--------|--------------------------------------|
| `query`   | string | Partial name to search for           |

**Response** (200 OK):

```json
{
  "data": [
    { "id": 7, "name": "Dumble", "slug": "dumble" }
  ]
}
```

**Rate-limit note:** Subject to the tighter search rate limit. The client retries on 429.

---

### Resolve Tags

```
GET /api/v1/tags
Authorization: Bearer <access_token>
```

Used by the AI planning step to find canonical tag slugs before constructing a `searchTones` `tags=` filter.

**Query parameters:**

| Parameter | Type   | Notes                                |
|-----------|--------|--------------------------------------|
| `query`   | string | Partial tag name to search for       |

**Response** (200 OK):

```json
{
  "data": [
    { "id": 3, "name": "clean", "slug": "clean" },
    { "id": 9, "name": "crunch", "slug": "crunch" }
  ]
}
```

**Rate-limit note:** Subject to the tighter search rate limit. The client retries on 429.

---

### Browse Tones by Collection

```
GET /api/v1/tones/{collection}
```

**Path:** `{collection}` is one of:

| Value        | Description                        | Paginated? |
|--------------|------------------------------------|------------|
| `trending`   | Trending tones (global feed)        | No (page 1 only) |
| `latest`     | Most recently uploaded              | No (page 1 only) |
| `favorited`  | Tones starred by the current user   | Yes        |
| `downloaded` | Tones downloaded by the current user | Yes       |
| `created`    | Tones created by the current user   | Yes        |

**Query parameters** (paginated collections only):

| Parameter   | Type    | Default | Notes                     |
|-------------|---------|---------|---------------------------|
| `page`      | integer | 1       | 1-indexed, max 100        |
| `page_size` | integer | 20      | Items per page            |
| `gear`      | string  | —       | Filter by gear type (see Gear Types below) |

**Gear types** (`gear` filter values): `amp`, `amp-cab`, `cab`, `pedal`, `outboard`, `space`, `experimental`. Empty string = all.

**Response** (200 OK):

```json
{
  "data": [ /* array of Tone objects */ ],
  "page": 1,
  "total_pages": 12,
  "total_count": 237
}
```

---

### Get Tone Detail

```
GET /api/v1/tones/{id}?architecture=2
```

Returns full metadata for a single tone.

**Response** (200 OK) — **Tone object**:

```json
{
  "id": 42,
  "title": "1987x 50W Clean",
  "description": "Marshall 1987x head, clean channel.",
  "format": "nam",
  "gear_type": "amp",
  "license": "CC BY 4.0",
  "download_count": 1823,
  "images": [
    { "url": "https://cdn.tone3000.com/tones/42/cover.jpg", "type": "cover" }
  ],
  "user": {
    "id": 7,
    "username": "tone_wizard",
    "avatar_url": "https://cdn.tone3000.com/avatars/7.jpg"
  },
  "created_at": "2024-11-01T12:34:56Z",
  "updated_at": "2024-11-05T08:00:00Z"
}
```

| Field            | Type    | Notes                                          |
|------------------|---------|------------------------------------------------|
| `id`             | integer | Tone identifier                                |
| `title`          | string  | Display name                                   |
| `description`    | string  | Nullable                                       |
| `format`         | string  | `"nam"` for NAM captures; must equal `"nam"` before downloading |
| `gear_type`      | string  | One of the gear type values above              |
| `license`        | string  | SPDX or custom license string                  |
| `download_count` | integer | Cumulative downloads                           |
| `images`         | array   | List of image objects with `url` and `type`    |
| `user`           | object  | Creator info — `id`, `username`, `avatar_url`  |
| `created_at`     | string  | ISO 8601 timestamp                             |

---

### List Models for a Tone

```
GET /api/v1/models?tone_id={id}&architecture=2&page={page}&page_size=25
```

Returns the downloadable model variants for a tone. A tone may have multiple models at different architectures or sample rates.

**Query parameters:**

| Parameter        | Value  | Notes                            |
|------------------|--------|----------------------------------|
| `tone_id`        | int    | Required                         |
| `architecture`   | `2`    | Filter to A2 / A2 Lite models    |
| `page`           | int    | 1-indexed                        |
| `page_size`      | int    | Max 25                           |

**Response** (200 OK):

```json
{
  "data": [ /* array of Model objects */ ],
  "page": 1,
  "total_pages": 1
}
```

**Model object:**

```json
{
  "id": 8,
  "tone_id": 42,
  "name": "Lite capture",
  "architecture_version": 2,
  "model_url": "https://www.tone3000.com/api/v1/models/8/download",
  "size": 184320,
  "checksum": "sha256:abcdef…",
  "license": "CC BY 4.0"
}
```

| Field                   | Type    | Notes                                              |
|-------------------------|---------|----------------------------------------------------|
| `id`                    | integer | Model identifier                                   |
| `tone_id`               | integer | Parent tone — must match the tone's `id`           |
| `name`                  | string  | Variant label                                      |
| `architecture_version`  | integer or string | `2` = NAM A2 / A2 Lite compatible      |
| `model_url`             | string  | Download endpoint (see below)                      |
| `size`                  | integer | File size in bytes (approximate; use for display only) |
| `checksum`              | string  | Nullable; SHA-256 hex prefixed with `sha256:`      |
| `license`               | string  | Nullable; falls back to parent tone's `license`    |

**Compatibility check:** A model is compatible with the Mighty Space A2 Lite if `architecture_version == 2` (string or integer comparison).

---

## Model Download

### Download a Model Binary

```
GET /api/v1/models/{id}/download
Authorization: Bearer <access_token>
```

**Path constraints:** The URL path must match `^/api/v1/models/[1-9][0-9]*/download(?:/[^/]+)?$`. Any other path is rejected as an invalid download route.

**Redirect behaviour:**  
The endpoint typically responds with `302` (or another 3xx) to a **signed, time-limited storage URL** (e.g. AWS S3). Follow up to **4 redirects** only.

Security rules for redirect chains:
- Each redirect target must be `https://`, port 443, no userinfo, no fragment.
- When crossing to a different origin, **strip the `Authorization` header** — signed storage URLs do not require (and must not receive) the bearer token.
- Abort on redirect loops (same URI visited twice).
- Do **not** allow redirect to `http://` or non-443 HTTPS.

**Final response** (200 OK):  
Raw NAM model bytes — a JSON file describing a WaveNet neural network:

```json
{
  "version": "0.7.0",
  "architecture": "WaveNet",
  "sample_rate": 48000,
  "config": { "…": "…" },
  "weights": [0.001, -0.002, "…"],
  "metadata": { "name": "…", "tags": [] }
}
```

Alternatively, the response may be a **SlimmableContainer** wrapping multiple submodels:

```json
{
  "architecture": "SlimmableContainer",
  "version": "0.7.0",
  "config": {
    "submodels": [
      { "model": { "architecture": "WaveNet", "…": "…" } }
    ]
  }
}
```

**Size limit:** 4 MB. Reject responses that exceed this before reading.

**Binary slot format (post-parse):**  
After JSON parsing the downloaded NAM file, the firmware expects an 8 192-byte binary slot:

| Offset | Size | Field         | Value                  |
|--------|------|---------------|------------------------|
| 0      | 4    | Magic         | `0x3241504d` (LE)      |
| 4      | 4    | Version       | `1` (LE)               |
| 8      | 4    | Sample rate   | `48000` (LE)           |
| 12     | 4    | Weight count  | `1871` (LE)            |
| 16     | 4    | Weight bytes  | `7484` (LE)            |
| 20     | 4    | **CRC32**     | CRC32 of bytes [32…7516) |
| 24     | 4    | Flag 1        | `1` (LE)               |
| 28     | 4    | Flag 2        | `0` (LE)               |
| 32     | 7484 | Weights       | 1871 × float32 LE      |
| 7516   | 676  | Padding       | `0xFF` bytes           |

The **CRC32** in the slot header uses the IEEE 802.3 / PKZIP polynomial (`0xEDB88320`). It covers the 7 484-byte weight block only (bytes 32–7515 inclusive).

---

## Error Responses

All endpoints return standard HTTP status codes:

| Status | Meaning                                                       |
|--------|---------------------------------------------------------------|
| 200    | OK                                                            |
| 302    | Redirect (model download — follow up to 4 hops)              |
| 400    | Bad request / invalid grant                                   |
| 401    | Unauthorized — access token expired or invalid; refresh or re-auth |
| 403    | Forbidden — scope or ownership check failed                   |
| 404    | Resource not found                                            |
| 429    | Rate limited — back off and retry later                       |
| 500    | Server error                                                  |

---

## Field Mapping: API → NamCapture

| API Field                     | NamCapture Field                    |
|-------------------------------|-------------------------------------|
| `tone.id`                     | `metadata.tone3000Id`               |
| `tone.title`                  | `name`                              |
| `tone.images[0].url`          | `metadata.imageUrl`                 |
| `tone.user.username`          | `metadata.creatorName`              |
| `tone.gear_type`              | `gearType` (mapped via enum)        |
| `tone.download_count`         | `metadata.downloadCount`            |
| `tone.description`            | `metadata.description`              |
| `tone.license` / `model.license` | `metadata.license`               |
| SHA-256 of downloaded bytes   | `sha256Hash`                        |
| `len(downloaded bytes)`       | `sizeBytes`                         |
| `architecture_version == "2"` | `modelType = NamModelType.a2Lite`   |

**Gear type mapping:**

| API `gear_type` | NamGearType   |
|-----------------|---------------|
| `amp`           | `amp`         |
| `amp-cab`       | `ampCab`      |
| `cab`           | `cab`         |
| `pedal`         | `pedal`       |
| (anything else) | `amp`         |

---

## Security Constraints

1. **Never** log, persist (in Hive/SharedPrefs/UserDefaults), or transmit tokens except through the secure session store (OS keychain).
2. **Never** forward the bearer token to a non-TONE3000 origin — strip `Authorization` before following cross-origin redirects.
3. **Never** accept `http://`, non-443, or fragment-bearing redirect targets.
4. **Never** exchange a consumed OAuth code more than once.
5. **Never** accept model files > 4 MB or non-JSON bodies from the download endpoint.
6. **Never** use a client-secret key (`t3k_cs_…`) in the mobile app — publishable keys only.

---

## Open Questions

- **Image variants:** The `images` array may contain multiple entries with different `type` values (cover, thumbnail, etc.). The current client uses `images[0]`. Future work: select by `type == "cover"` or `type == "thumbnail"`.
- **User profile endpoint:** No `/api/v1/me` or `/api/v1/users/me` endpoint was observed. The user's display name is not available from the token response alone — it comes from the creator field on tones they created.
- **WebSocket / push:** No real-time endpoints were observed. Poll for transfer status.
- **Scopes:** OAuth scopes were not documented in the reference code. The `prompt=select_tone` hint controls the UI flow. Minimum required scope is implicit in the publishable key grant.
- **Search rate limit quota:** The exact per-minute limit for the `/tones/search`, `/makes`, and `/tags` endpoints has not been published. The client uses a 2-retry budget with `Retry-After` back-off; tune `maxRetries` if production traffic hits limits.
- **Makes/tags response shape:** The documented `{id, name, slug}` shape is based on typical REST conventions. Verify field names against actual API responses when testing.
