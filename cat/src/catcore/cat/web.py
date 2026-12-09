"""Slack's own API, as cat's `Slack`.

Four calls of Slack's Web API, through Slack's own client library: who cat
is (`auth.test`), post a message (`chat.postMessage`), a message's lasting
address (`chat.getPermalink`), and a person's name (`users.info`).
"""
from __future__ import annotations

from typing import Any


class WebSlack:
    def __init__(self, token: str, client: Any = None) -> None:
        if client is None:
            from slack_sdk import WebClient

            client = WebClient(token=token)
        self._client = client
        self._own = ""

    def own_id(self) -> str:
        if not self._own:
            self._own = str(self._client.auth_test()["user_id"])
        return self._own

    def post(self, channel: str, thread: str | None, text: str) -> str:
        sent = self._client.chat_postMessage(channel=channel, thread_ts=thread or None, text=text,
                                             unfurl_links=False, unfurl_media=False)
        return str(sent["ts"])

    def link(self, channel: str, ts: str) -> str:
        return str(self._client.chat_getPermalink(channel=channel, message_ts=ts)["permalink"])

    def name(self, user: str) -> str:
        found = self._client.users_info(user=user)["user"]
        return str(found.get("real_name") or (found.get("profile") or {}).get("display_name") or found.get("name") or "")
