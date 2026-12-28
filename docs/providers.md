# Making a provider

A provider is a Python package with an entry point in `ovos.tv.provider`. Call it `ovos-tv-provider-<name>`, so the
control panel finds its page, if it has one.

```toml
[project.entry-points."ovos.tv.provider"]
village = "ovos_tv_provider_village:VillageProvider"
```

```python
from ovos_media_provider_tv.provider import STREAM, Channel, Programme, TVProvider


class VillageProvider(TVProvider):
    name = "village"             # the same as the entry point
    title = "Our village"        # shown in the control panel

    def channels(self, lang, country):
        return [Channel(id="square", name="The square", kind=STREAM, says=["the square", "square tv"],
                        url="https://tv.example.org/square.m3u8", site="https://tv.example.org",
                        sender="The village television", why="Our own channel, free for everybody to show")]

    def programmes(self, channel, start, end, lang):
        return [Programme(start=start, end=end, title="The market")]
```

- **`sender` and `why` are required.** A channel without them is left out. Write who sends it, and on what ground it may be
  shown outside the station's own page: a licence, terms that allow it, the station's own offer to embed it.
- **`terms`** on the provider, `{"en-US": "…", "da-DK": "…"}`, when the station keeps its rights, sets conditions, or says nothing
  clear. The provider is then off until the user has read it in the control panel and turned it on. When a station says no, don't make it.
- **Only what the station shows everybody:** no key taken from an app, no way around a login, a country limit or copy protection.
- **`says`** is what one can call the channel, in the language asked for, in small letters. They become sentences like
  "show the square".
- **Times** are seconds since 1970 (UTC). `end` may be `None` when it isn't known.

| `kind` | What it is | Needs |
|---|---|---|
| `FILMS` | films after each other by the clock | `programmes` with `url` (H.264 MP4), `id` and `end`, without holes; leave 10 seconds (`CARD`) for the title card before each |
| `STREAM` | a live stream | `url` to an HLS playlist other pages may read (CORS) |
| `PLAYER` | the station's own player | `url` to the page the station offers for embedding |

The programmes are for ovos-skill-tv's guide. None of your own? Give back `[]`, and a channel of the same name in the TV guide lends its. A channel people watch from
other countries can say whose guide it is in: `listing=("FR", "France 24 English")`. That guide is fetched when somebody asks what is
on the channel, at most once a day.

**A logo.** The TV guide has those of ordinary channels, found by the channel's name (or by `listing`). Another channel can give its own:
`logo="https://…/logo.png"`, best one that is seen on a dark ground. Without one its first letter is shown.

**Who is behind it.** Every channel should say who owns it and who pays for it, in the same words for all, without judging:
`owner="state"` (or `"public"` for a public corporation, `"parliament"`, or a name: `"Alpac Capital"`), `paid_by=("state", "ads")`
with the most first, `paid_from="FR"` for the country, or `"UN"` or `"EU"`, and `behind_source="https://…"` where one can read it.
The words are made in the user's language: "Owner: the state (France). Funding: the state, advertising." They stand at the channel in
the control panel, and ovos-skill-tv answers "who is behind France 24?". Look each channel up, and leave out what you don't know.
[State Media Monitor](https://statemediamonitor.com) tells it the same way for many: use what it says about ownership and money,
not its grades. `paid_by` can be `state`, `public`, `licence` (a licence fee or a levy on media), `parliament`, `international`,
`ads`, `private` and `donations`. When only some of it can be found, put `unknown` last: it is then said that we lack information about the rest.

**A channel that sends now and then,** as a parliament that is on during its meetings: `sometimes=True`. When there is no picture,
ovos-skill-tv says that it isn't on right now, instead of that something is wrong, and tries again.

**A player with one page for each video,** as PeerTube has: give the channel a `queue`, and they are shown one after the other and round
again. Each is the address and how many seconds it lasts; `{at}` in the address becomes the second to go on from, after somebody
has spoken: `queue=(("https://videos.example.org/embed/abc?start={at}", 634), …)`. `url` is needed too, as for every player. The
television goes by the clock, since it can't see into the player. A queue of one isn't shown again: let its player begin again itself.

`find(words, lang)` gives films by name, so "play …" finds them. Give back only what was really named.
`settings` is a dict that is kept; call `save()` after a change, and `changed()` when there are other channels than before.
The whole contract is in [provider.py](../ovos_media_provider_tv/provider.py).
`bus` is OVOS' messagebus, for a control panel page of the provider's own: listen on it from the start, also when it isn't connected yet.

**Without ovos-skill-tv** a stream, a film and the page of a player are played as they are, a `queue` only by the channel's `url`, and a film
that is `mute` not at all, since it would have its sound.

## In a house

A provider that is turned on in Emkay Home is lent to the house's Emkays: its channels and programmes, not its settings. `terms` should
therefore be true for that too. The panel says it below them. A channel of the kind `player` can't be shown on another screen; if the
source has a stream it allows others to show, use that.
