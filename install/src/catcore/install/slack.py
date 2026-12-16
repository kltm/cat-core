"""The Slack app cat is reached through, as a manifest for Slack.

A person creates the app from it, in their browser: Slack's "Create an app"
page takes a manifest. The fields are those of Slack's documentation ("App
manifest reference"). Slack then gives the app two secrets, which the person
puts in files: the signing secret, and, once the app is installed in the
workspace, the bot's token.
"""
from __future__ import annotations

import yaml
from catcore.contracts import model

#: What cat may do in Slack: hear a mention, read the messages of the
#: channels and direct conversations it is in, post, react to a person's
#: message so that they know it was taken up, read a person's name, and read
#: a file attached to a message it is given.
#:
#: Asking for less than cat calls is invisible while it runs. `reactions_add`
#: was called from the day `web.seen` was written with `reactions:write`
#: absent here, and because that call swallows its failure so that no turn is
#: lost for an emoji, nothing ever said so.
SCOPES: tuple[str, ...] = ("app_mentions:read", "chat:write", "channels:history", "groups:history",
                           "im:history", "users:read", "reactions:write", "files:read")

#: What Slack tells cat about: a mention, and a message in a public channel,
#: a private channel, or a direct conversation that cat is in.
EVENTS: tuple[str, ...] = ("app_mention", "message.channels", "message.groups", "message.im")

#: Where cat receives Slack's events, on the installation's host.
EVENTS_PATH = "/cat/slack/events"


def manifest(settings: model.Settings, name: str) -> str:
    if settings.host is None:
        raise ValueError("the settings name no host")
    made = {
        "display_information": {"name": name, "description": "This group's assistant for research requests."},
        "features": {
            "app_home": {"home_tab_enabled": False, "messages_tab_enabled": True,
                         "messages_tab_read_only_enabled": False},
            "bot_user": {"display_name": name, "always_online": True},
        },
        "oauth_config": {"scopes": {"bot": list(SCOPES)}},
        "settings": {
            "event_subscriptions": {"request_url": f"https://{settings.host.address}{EVENTS_PATH}",
                                    "bot_events": list(EVENTS)},
            "org_deploy_enabled": False,
            "socket_mode_enabled": False,
            "token_rotation_enabled": False,
        },
    }
    return yaml.safe_dump(made, sort_keys=False)
