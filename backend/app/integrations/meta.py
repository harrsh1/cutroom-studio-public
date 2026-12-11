"""Instagram Login transport. Never include a URL, body, or token in exceptions."""

from urllib.parse import urlencode
from time import time
import httpx
from ..config import settings

SCOPES = {
    "instagram_business_basic",
    "instagram_business_content_publish",
    "instagram_business_manage_insights",
}
UNIFIED_SCOPES = {"instagram_basic", "instagram_content_publish", "instagram_manage_insights"}


class MetaError(RuntimeError):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(f"Meta HTTP {status}, code {code}")


class Meta:
    def __init__(self, client=None):
        self.client = client or httpx
        self.cfg = settings()
        host = "graph.facebook.com" if self.cfg.meta_login_mode == "unified" else "graph.instagram.com"
        self.base = f"https://{host}/{self.cfg.graph_version}"

    def request(self, method, url, token=None, **kwargs):
        try:
            r = self.client.request(
                method,
                url,
                timeout=30,
                headers={"Authorization": f"Bearer {token}"} if token else {},
                **kwargs,
            )
            body = r.json()
        except (ValueError, httpx.HTTPError):
            raise RuntimeError("Meta response unavailable") from None
        if r.is_error or "error" in body:
            raise MetaError(
                r.status_code,
                body.get("error", {}).get("code") if isinstance(body.get("error"), dict) else None,
            )
        return body

    def authorize(self, state):
        if self.cfg.meta_login_mode == "unified":
            c = self.cfg
            if not (
                c.meta_app_id.isdecimal()
                and c.meta_config_id.isdecimal()
                and c.meta_app_secret
                and c.origin.startswith("https://")
            ):
                raise ValueError(
                    "Configure Meta App ID, App Secret, Unified Login configuration ID and HTTPS origin"
                )
            return "https://www.facebook.com/dialog/oauth?" + urlencode(
                {
                    "client_id": c.meta_app_id,
                    "config_id": c.meta_config_id,
                    "display": "popup",
                    "override_default_response_type": "true",
                    "redirect_uri": c.redirect_uri,
                    "response_type": "code",
                    "state": state,
                    "prompt": "login",
                }
            )
        if not self.cfg.instagram_app_id or not self.cfg.instagram_app_secret:
            raise ValueError("Configure Instagram App ID and App Secret")
        return "https://www.instagram.com/oauth/authorize?" + urlencode(
            {
                "client_id": self.cfg.instagram_app_id,
                "redirect_uri": self.cfg.redirect_uri,
                "scope": ",".join(sorted(SCOPES)),
                "state": state,
                "response_type": "code",
                "force_reauth": "true",
                "enable_fb_login": "false",
            }
        )

    def exchange(self, code):
        if self.cfg.meta_login_mode == "unified":
            return self.exchange_unified(code)
        short = self.request(
            "POST",
            "https://api.instagram.com/oauth/access_token",
            data={
                "client_id": self.cfg.instagram_app_id,
                "client_secret": self.cfg.instagram_app_secret,
                "grant_type": "authorization_code",
                "redirect_uri": self.cfg.redirect_uri,
                "code": code,
            },
        )
        item = short["data"][0] if "data" in short else short
        scopes = item.get("permissions", [])
        if isinstance(scopes, str):
            scopes = scopes.split(",")
        if not SCOPES.issubset(scopes):
            raise ValueError("Required Instagram permissions were not granted")
        long = self.request(
            "GET",
            "https://graph.instagram.com/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": self.cfg.instagram_app_secret,
                "access_token": item["access_token"],
            },
        )
        identity = self.identity(long["access_token"])
        if str(item["user_id"]) not in {str(identity["user_id"]), str(identity.get("id", ""))} or identity[
            "account_type"
        ].upper() not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}:
            raise ValueError("Professional account identity could not be confirmed")
        return identity, long, scopes

    def exchange_unified(self, code=None, *, token=None, remember=None):
        c = self.cfg

        def call(stage, *args, **kwargs):
            try:
                return self.request(*args, **kwargs)
            except MetaError as e:
                raise ValueError(f"{stage}: Meta HTTP {e.status}, code {e.code}") from None
            except RuntimeError:
                raise ValueError(f"{stage}: no response from Meta") from None

        if not token:
            exchange=call("code exchange","GET",self.base+"/oauth/access_token",params={
                "client_id":c.meta_app_id,"client_secret":c.meta_app_secret,"redirect_uri":c.redirect_uri,"code":code})
            token=exchange.get("access_token")
            if not token:raise ValueError("code exchange: no token returned")
            if remember:remember(token)
        debug = call(
            "token validation",
            "GET",
            self.base + "/debug_token",
            c.meta_app_id + "|" + c.meta_app_secret,
            params={"input_token": token},
        )["data"]
        if not debug.get("is_valid") or str(debug.get("app_id")) != c.meta_app_id:
            raise ValueError("Meta did not validate this grant for the configured app")
        missing = UNIFIED_SCOPES - set(debug.get("scopes", []))
        if missing:
            raise ValueError("Missing grant: " + ", ".join(sorted(missing)))
        subject = call(
            "business discovery", "GET", self.base + "/me", token, params={"fields": "id,client_business_id"}
        )
        accounts = call(
            "account discovery",
            "GET",
            self.base + "/me/assigned_instagram_accounts",
            token,
            params={"fields": "id,username", "limit": 2},
        )
        if len(accounts["data"]) != 1 or accounts.get("paging", {}).get("next"):
            raise ValueError("Select exactly one professional Instagram account during login")
        item = accounts["data"][0]
        # For real BISU grants /me can return only client_business_id. The
        # app-validated debug_token response identifies the system user.
        subject_id=subject.get("id") or (debug.get("user_id") if debug.get("type")=="SYSTEM_USER" else None)
        if not item.get("id") or not subject_id:
            raise ValueError("Account discovery did not return verified IDs")
        if not item.get("username"):
            resolved = call(
                "account discovery",
                "GET",
                self.base + "/" + str(item["id"]),
                token,
                params={"fields": "id,username"},
            )
            if str(resolved.get("id")) != str(item["id"]) or not resolved.get("username"):
                raise ValueError("Account discovery did not return a verified username")
            item = resolved
        # This configuration uses a 60-day grant. Enforce a local ceiling too.
        expiry = min(
            [60 * 86400]
            + [
                int(debug[k]) - int(time())
                for k in ("expires_at", "data_access_expires_at")
                if int(debug.get(k) or 0) > 0
            ]
        )
        if expiry <= 0:
            raise ValueError("Meta grant expired")
        return (
            {
                "id": str(subject_id),
                "user_id": str(item["id"]),
                "username": item["username"],
                **(
                    {"client_business_id": str(subject["client_business_id"])}
                    if subject.get("client_business_id")
                    else {}
                ),
                "config_id": c.meta_config_id,
                "app_id": c.meta_app_id,
            },
            {"access_token": token, "expires_in": expiry},
            debug["scopes"],
        )

    def identity(self, token):
        result = self.request(
            "GET", self.base + "/me", token, params={"fields": "id,user_id,username,account_type"}
        )
        return result["data"][0] if "data" in result else result

    def refresh(self, token):
        if self.cfg.meta_login_mode == "unified":
            raise PermissionError("Reconnect the Unified Login grant in Instagram accounts")
        return self.request(
            "GET",
            "https://graph.instagram.com/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": token},
        )

    def quota(self, uid, token):
        row = self.request(
            "GET",
            f"{self.base}/{uid}/content_publishing_limit",
            token,
            params={"fields": "quota_usage,config"},
        )["data"][0]
        return row["quota_usage"] < row["config"]["quota_total"]

    def container(self, uid, token, url, caption):
        return self.request(
            "POST",
            f"{self.base}/{uid}/media",
            token,
            data={"video_url": url, "media_type": "REELS", "caption": caption, "is_ai_generated": "true"},
        )["id"]

    def status(self, cid, token):
        return self.request("GET", f"{self.base}/{cid}", token, params={"fields": "status_code"})[
            "status_code"
        ]

    def publish(self, uid, cid, token):
        return self.request("POST", f"{self.base}/{uid}/media_publish", token, data={"creation_id": cid})[
            "id"
        ]

    def verify(self, mid, token):
        return self.request(
            "GET",
            f"{self.base}/{mid}",
            token,
            params={"fields": "id,owner,media_product_type,permalink,timestamp"},
        )

    def insights(self, mid, token):
        metrics, unavailable = {}, []
        for metric in (
            "views",
            "reach",
            "ig_reels_avg_watch_time",
            "ig_reels_video_view_total_time",
            "shares",
            "saved",
            "comments",
            "likes",
            "follows",
            "reels_skip_rate",
        ):
            try:
                rows = self.request("GET", f"{self.base}/{mid}/insights", token, params={"metric": metric})[
                    "data"
                ]
                value = rows[0]["values"][-1]["value"] if rows and rows[0].get("values") else None
            except MetaError as exc:
                if exc.code != 100:
                    raise
                value = None
            if value is None:
                unavailable.append(metric)
            else:
                metrics[metric] = value
        return {"metrics": metrics, "unavailable": unavailable}
