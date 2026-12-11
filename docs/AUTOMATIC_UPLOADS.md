# Automatically upload the finished Reels

**Start here:** [Publishing calendar](http://127.0.0.1:8080/#calendar) lists the Mars, Moon, Venus and pencil videos under **Verified local Reels**. The calendar shows these files before account connection. They are not published or scheduled merely by appearing there.

## One-time Meta and hosting setup

1. Use an Instagram **Business or Creator** account. In the [Meta App Dashboard](https://developers.facebook.com/apps/), configure the Instagram product with **Instagram Login**. For your own account, add it to the app and complete any tester invitation/authorization Meta asks for. Apps serving others need the applicable review/access level.
2. Choose a stable public HTTPS hostname. Point it at the always-on machine serving the studio. Follow [the self-hosted HTTPS and storage guide](FREE_MEDIA.md#publishing-from-your-own-hardware). The browser must be able to complete the callback and Meta must be able to fetch a signed MP4 URL without logging in to the studio.
3. Set the server-side values in `.env` (substitute your real hostname and app credentials):

   ```dotenv
   STUDIO_HOST=studio.your-domain.com
   ORIGIN=https://studio.your-domain.com
   INSTAGRAM_APP_ID=<Instagram App ID>
   INSTAGRAM_APP_SECRET=<Instagram App Secret>
   S3_PUBLIC_ENDPOINT=https://studio.your-domain.com
   ```

   The last value assumes the supplied Caddy signed-object route in front of SeaweedFS. Retain the **private** `S3_ENDPOINT` (`http://127.0.0.1:59000` on this native Windows setup, `http://storage:8333` for the Compose storage overlay). Keep the bucket private. A supported public S3 endpoint can also serve the signed URLs.
4. Register the exact OAuth redirect **`https://studio.your-domain.com/api/oauth/callback`** and signed deauthorization callback `/api/oauth/deauthorize` with Meta. The integrated studio requests `instagram_business_basic`, `instagram_business_content_publish`, and `instagram_business_manage_insights`. See [META.md](META.md) for the documented contract.
5. Restart the API and workers to load the configuration. On this Windows studio: `.\scripts\stop-local.ps1 -AppsOnly`, then `.\scripts\start-local.ps1`. Open the **public origin**, sign in, select **Instagram accounts → Connect Instagram**, grant the scopes, select the identity, and **Confirm identity**.

## Stage and publish this batch

1. Leave automation paused while setting up. Open **Publishing calendar → Verified local Reels**. Select the cuts you want.
2. Leave **Publish queued Reels only** checked if uploading the existing batch. This mode does not start new video production or require an OpenAI key. **Preview slots** shows the selected handle and exact times in `Asia/Kolkata`. Four-hour boundaries are 00:00, 04:00, 08:00, 12:00, 16:00 and 20:00. The planner leaves at least ten minutes for approval and avoids occupied slots.
3. Click **Stage for @youraccount**. The API verifies the exact video, caption and ten-check report against trusted receipts, copies the master to private object storage and creates an approval request. Repeating the action returns the existing job for that account. An existing, rejected, missed or uncertain job is not silently reset.
4. Open **Approval queue**. Watch each signed preview and review its caption and QA report. **Approve this cut** binds your approval to that particular video and publishing text. Then **Resume automation**. Keep the PC/server, object store, workers and beat scheduler running.
5. At each slot the release worker checks eligibility and quota, signs the MP4, creates a `REELS` container, waits for processing, publishes, then reads back the media ID and owner. Check **Published Reels** for the verified permalink. Missed slots are skipped. If Meta's publish response is uncertain, use the existing reconciliation control after checking the account; do not re-upload the Reel.

**First five:** only five distinct, explicitly approved **and verified** publications on that account enable autonomy. Uploading all four current cuts would leave the account at four, not five. For new studio-generated content, configure the creative provider and choose **Settings → Enable new video generation**. Normal productions already flow through QA, approvals and publishing; they do not need local import.

## Which files are eligible?

When you edit the time of a Reel that still needs approval, **Save time and approve** applies both changes together. A conflict or stale approval saves neither. **Save schedule** is still available when you only want to change the time. Check the saved-time receipt and the calendar’s paused indicator.

**Change one upload time:** in **Publishing calendar**, open the staged Reel, edit **Publish date and time** in the displayed studio timezone and click **Save schedule**. A future minute outside the default four-hour grid is allowed. The change keeps the existing QA/approval status; it does not approve the video or resume a paused account. An occupied slot or an upload already started cannot be moved.

`EXPORT_ROOT` defaults to `exports/`. In Compose the API mounts that folder read-only. Copy the original export folders along with the project when moving to a server:

```text
exports/space-shorts/mars-blue-hour/
exports/space-shorts/moon-chair-test/
exports/space-shorts/venus-clock-race/
exports/falling-together/
```

Each folder needs its original `<slug>.mp4`, `caption.txt` and `evidence/qa.json`. This importer is for these previously audited one-off releases: `backend/app/release_catalog.py` pins their digests, not just the word “PASS” in a user-provided report. A changed cut/caption must be reviewed again. Credentials and login cookies are never inputs to the importer.
