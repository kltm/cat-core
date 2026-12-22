"""Slack's own API, as cat's `Slack`.

Calls of Slack's Web API, through Slack's own client library: who cat is
(`auth.test`), post a message (`chat.postMessage`), a message's lasting
address (`chat.getPermalink`), a person's name (`users.info`), the files on
a message (`conversations.replies`), and one file (`files.info`, then its
private address with cat's token, which needs the scope `files:read`).
"""
from __future__ import annotations

from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from .slack import Attached, Earlier, attached

#: The reaction cat puts on a person's message when it takes it up. kltm,
#: 2026-12-12, after a two-minute turn read as silence: "I'd use the 'cat'
#: reaction to show that it was seen. I'm not sure the check is needed when
#: answered, as we'll have an answer."
SEEN = "cat"


class WebSlack:
    def __init__(self, token: str, client: Any = None) -> None:
        if client is None:
            from slack_sdk import WebClient

            client = WebClient(token=token)
        self._client = client
        self._token = token
        self._own = ""

    def files(self, channel: str, ts: str, thread: str = "") -> list[Attached]:
        found = self._client.conversations_replies(channel=channel, ts=thread or ts, latest=ts, oldest=ts,
                                                   inclusive=True, limit=5)
        return [one for message in found.get("messages") or [] if message.get("ts") == ts
                for one in attached(message.get("files"))]

    def earlier(self, channel: str, root: str, before: str, most: int = 40) -> list[Earlier]:
        try:
            found = self._client.conversations_replies(channel=channel, ts=root, latest=before, inclusive=False,
                                                       limit=200)
        except Exception:  # noqa: BLE001 -- Slack refused: cat goes on with what it was given
            return []
        said = [Earlier(ts=str(one["ts"]), user=str(one.get("user") or one.get("bot_id") or ""),
                        text=str(one.get("text") or ""), files=tuple(attached(one.get("files"))))
                for one in found.get("messages") or [] if one.get("ts")]
        return [one for one in said if float(one.ts) < float(before) and (one.text.strip() or one.files)][-most:]

    def download(self, file_id: str, most: int) -> bytes | None:
        try:
            info = self._client.files_info(file=file_id)["file"]
        except Exception:  # noqa: BLE001 -- Slack refused: the scope is missing, or the file is gone
            return None
        address = str(info.get("url_private_download") or info.get("url_private") or "")
        if not address.startswith("https://files.slack.com/") or int(info.get("size") or 0) > most:
            return None
        try:
            with urlopen(Request(address, headers={"Authorization": f"Bearer {self._token}"}),
                         timeout=60) as reply:
                # Without the scope Slack answers with its sign-in page, not the file.
                if "text/html" in (reply.headers.get("Content-Type") or "") and "html" not in str(info.get("mimetype")):
                    return None
                content = reply.read(most + 1)
        except (URLError, OSError):
            return None
        return content if len(content) <= most else None

    def own_id(self) -> str:
        if not self._own:
            self._own = str(self._client.auth_test()["user_id"])
        return self._own

    def post(self, channel: str, thread: str | None, text: str) -> str:
        sent = self._client.chat_postMessage(channel=channel, thread_ts=thread or None, text=text,
                                             unfurl_links=False, unfurl_media=False)
        return str(sent["ts"])

    def seen(self, channel: str, ts: str) -> None:
        """React to a person's message, so that they know it was taken up
        before the answer, which may be two minutes away. A turn is never
        failed for this: an app without `reactions:write` simply does not
        react, and one that already reacted is not an error either."""
        try:
            self._client.reactions_add(channel=channel, timestamp=ts, name=SEEN)
        except Exception:  # noqa: BLE001 -- the answer matters; the emoji does not
            return

    def link(self, channel: str, ts: str) -> str:
        return str(self._client.chat_getPermalink(channel=channel, message_ts=ts)["permalink"])

    def name(self, user: str) -> str:
        found = self._client.users_info(user=user)["user"]
        return str(found.get("real_name") or (found.get("profile") or {}).get("display_name") or found.get("name") or "")
