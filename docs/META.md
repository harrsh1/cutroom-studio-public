# Meta contract checked December 10, 2026

**Unified Login option (December 11):** set `META_LOGIN_MODE=unified`, `META_APP_ID`, `META_CONFIG_ID` and the server-only `META_APP_SECRET`. Use the exact HTTPS callback displayed in Settings. The app uses Meta's configuration-backed dialog with session-bound state, exchanges the code on `graph.facebook.com`, checks the grant's app ID, validity and required scopes, then resolves the shared professional account via `/me/assigned_instagram_accounts`. Share exactly one account per connection. The system-user `/me` is not the Instagram account. This setup uses an expiring grant; reconnect when it expires rather than sending it through standalone Instagram token refresh. New connections remain paused pending identity confirmation. See [Meta’s Unified Login setup](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started/). The remaining notes below describe standalone Instagram Login.

This integration uses **Instagram API with Instagram Login**. It does not require users to provide Instagram passwords or scrape Instagram. Business and Creator accounts are eligible; personal accounts are not eligible for this flow.

Official references consulted:

- [Graph API changelog](https://developers.facebook.com/docs/graph-api/changelog/) — `v27.0`, introduced November 4, 2026.
- [Business Login for Instagram](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login/) — authorization, short/long token exchange, refresh.
- [Get started](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/get-started/) — `/me`, account types and identity fields.
- [Content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/) — permissions, host, containers, quota, disclosure, status and publishing.
- [IG User Media](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media/) — Reel file constraints.
- [Instagram Insights](https://developers.facebook.com/docs/instagram-platform/insights/) — insight permission, missing data and ownership constraints.

## App configuration

1. Create a Meta business app with the Instagram product and **Instagram Login**. Use its Instagram App ID/Secret. Register `${ORIGIN}/api/oauth/callback` **exactly**. Register `${ORIGIN}/api/oauth/deauthorize` for signed deauthorization requests. Configure the business's own privacy policy and deletion contact/instructions in the Meta dashboard.
2. Request `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_insights`. Standard Access is for accounts you own/manage and have added to the app. Obtain App Review/Advanced Access when serving other accounts; complete any Meta business verification, PPA or 2FA requirements that apply.
3. The session-bound `state` is single-use and expires after ten minutes. The server exchanges the code at `api.instagram.com/oauth/access_token`, exchanges the short token for a long token and verifies `/me`. The callback stores only the encrypted long token and prompts for account confirmation. Graph calls use bearer authorization. Keep query-string access logging off on the callback.
4. Each authorized account is separate. Expiring long-lived tokens refresh server-side within six days of expiry; an expired/revoked token requires reconnection. Disconnect deletes the local token and pauses the account. Users can revoke the grant in Instagram; signed deauthorization callbacks and Graph permission errors are handled.

## Publication

The local master is a faststart MP4, H.264/yuv420p, AAC stereo at 48 kHz, 128 kbps target. Default is 1080×1920 at 30 fps. Meta's reference specifies MOV/MP4, no edit lists, front-loaded `moov`, HEVC or H.264, 23–60 fps, maximum width 1920, 3 seconds to 15 minutes, maximum 300 MB. The studio targets a narrower set. Keep the API version pinned until its contract has been revalidated.

The release worker checks the account quota, verifies the stored master hash, creates a `REELS` container with an expiring URL, sets `is_ai_generated=true`, polls `status_code`, and sends `media_publish` only for `FINISHED`. It makes at most five processing polls at one-minute intervals. Only a read-back of the media ID, matching owner and `media_product_type=REELS` creates a `published_reels` record. Missing IDs and ambiguous responses do not count.

**Validation boundary:** these contracts were checked against Meta's documentation and tested with mocked responses. App Review, account eligibility, public URL retrieval, a real user grant, publication and insights have not been verified on a live account.
