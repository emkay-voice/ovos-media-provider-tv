# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-media-provider-tv/main/icon.png' card_color='#01579B' width='50' height='50' style='vertical-align:bottom'/> TV channels

"Play France 24": television channels and films by their name, for OpenVoiceOS' media player. The channels come from *providers*, one
small package for each source, and from what you add yourself. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS with
[a screen that can show it](#the-screen).

This is an alpha.

## Examples

- "Play UN TV", "play DR1"
- "Play Big Buck Bunny" – a film, when a provider has it

With [ovos-skill-tv](https://github.com/emkay-voice/ovos-skill-tv) you also get "next channel", a TV guide to ask, title cards and
subtitles for the films, and screens in other rooms. It uses the channels here. You don't need it to see them.

## Copyright

There are no streams in this package:

- **A provider** says for each channel who sends it and why it may be shown. A channel that doesn't is left out.
- **What you add yourself** is yours to judge. You need to have the right to watch it that way – the page asks you to say so.
  Not everything with an address is free to use: many lists on the net hold channels that were never meant to be passed
  on. We don't link to such lists.

## Providers

| | |
|---|---|
| [ovos-tv-provider-archive](https://github.com/emkay-voice/ovos-tv-provider-archive) | old films and cartoons from the Internet Archive, chosen by hand and free to show |
| [ovos-tv-provider-public](https://github.com/emkay-voice/ovos-tv-provider-public) | the United Nations' and the European Union's own television |
| [ovos-tv-provider-dr](https://github.com/emkay-voice/ovos-tv-provider-dr) | DR1, DR2 and DR Ramasjang, live, in Denmark; you turn it on yourself |
| [ovos-tv-provider-dk-regions](https://github.com/emkay-voice/ovos-tv-provider-dk-regions) | TV 2 Fyn, TV2 Bornholm, Kosmopol, tvSyd and TV2 Østjylland, live, in Denmark; you turn it on yourself |
| [ovos-tv-provider-parliaments](https://github.com/emkay-voice/ovos-tv-provider-parliaments) | parliaments from twelve countries, live; you turn it on yourself |
| [ovos-tv-provider-ebc](https://github.com/emkay-voice/ovos-tv-provider-ebc) | TV Brasil, Canal Gov and Canal Educação, live; you turn it on yourself |
| [ovos-tv-provider-voa](https://github.com/emkay-voice/ovos-tv-provider-voa) | Voice of America, paid for by the US government: Persian, Russian and Mandarin, live; you turn it on yourself |
| [ovos-tv-provider-youtube](https://github.com/emkay-voice/ovos-tv-provider-youtube) | YouTube channels you follow, in YouTube's own player |
| [ovos-tv-provider-peertube](https://github.com/emkay-voice/ovos-tv-provider-peertube) | channels and playlists you follow on any PeerTube server, in the server's own player |
| [ovos-tv-provider-twitch](https://github.com/emkay-voice/ovos-tv-provider-twitch) | Twitch channels you follow, live, in Twitch's own player; you turn it on yourself |

Each source has its own terms, and that is why each is a package of its own. One with something to accept is **off until you turn it
on**: the control panel shows its terms first, and you judge yourself whether it is all right for you.

Install one of the others, and its channels are there at once. Turn a provider off again in the control panel. To make one:
[docs/providers.md](https://github.com/emkay-voice/ovos-media-provider-tv/blob/main/docs/providers.md).

## Your own channels

In the control panel (Television → My channels): the address of one stream (HLS, `https://….m3u8`) and a name, or
the address of a list (M3U) from your own television provider. A browser can only play a stream whose station allows
other pages to read it; if one stays black, that is mostly why. The addresses stay in the settings on the device.

## The screen

The picture is shown by ovos-media, OpenVoiceOS' media service.

- **A station's own player** (UN TV, YouTube, PeerTube, Twitch) is a web page, and needs
  [ovos-video-plugin-browser](https://github.com/emkay-voice/ovos-video-plugin-browser): the screen in a browser. Emkay has it.
- **A stream or a film** is an ordinary video, so another video player of ovos-media's will do too.

A device that can't show a picture never plays the sound alone: OpenVoiceOS says that it can't play it. Which devices can, is
known from what their media player says of itself, and from `video_players` in `mycroft.conf`.

## Without the control panel

The settings are in `~/.config/mycroft/media_providers/tv.json`:

| Setting | Default | What it does |
|---|---|---|
| `own` | `[]` | Your own channels: `{"id": …, "name": …, "url": …}`. `id` is a short name of your own, different for each, `name` is what you say, and `url` starts with `https://` and is a stream (`.m3u8`) |
| `off` | `[]` | Providers that are turned off, by name |
| `accepted` | `[]` | Providers with terms that you have read and accept, by name. They are off until they stand here |
| `providers` | `{}` | Each provider's own settings, by its name |

For example, a channel of your own:

```json
{
  "own": [
    {
      "id": "garden-tv",
      "name": "Garden TV",
      "url": "https://tv.example.org/garden.m3u8"
    }
  ]
}
```

Make the file if it isn't there. If it is, add your line inside its `{ }` and keep the rest. Restart OpenVoiceOS afterwards. Your own
channels are yours to judge: see [Copyright](#copyright).

**Providers.** Their names are `archive`, `public`, `youtube`, `peertube`, `twitch`, `dr`, `dk-regions`, `parliaments`,
`ebc` and `voa`. Those without terms
are on when they are installed: write the name in `off` to turn one off. The others have something to accept first, so how to
turn them on stands in their own READMEs, next to the terms:
[dr](https://github.com/emkay-voice/ovos-tv-provider-dr#without-the-control-panel),
[dk-regions](https://github.com/emkay-voice/ovos-tv-provider-dk-regions#without-the-control-panel),
[parliaments](https://github.com/emkay-voice/ovos-tv-provider-parliaments#without-the-control-panel),
[ebc](https://github.com/emkay-voice/ovos-tv-provider-ebc#without-the-control-panel),
[voa](https://github.com/emkay-voice/ovos-tv-provider-voa#without-the-control-panel) and
[twitch](https://github.com/emkay-voice/ovos-tv-provider-twitch#without-the-control-panel). The settings that go in `providers`
are in [archive](https://github.com/emkay-voice/ovos-tv-provider-archive#without-the-control-panel),
[youtube](https://github.com/emkay-voice/ovos-tv-provider-youtube#without-the-control-panel),
[peertube](https://github.com/emkay-voice/ovos-tv-provider-peertube#without-the-control-panel) and
[twitch](https://github.com/emkay-voice/ovos-tv-provider-twitch#without-the-control-panel).

**To turn it all off,** write this in `~/.config/mycroft/mycroft.conf` and restart OpenVoiceOS:

```json
{
  "media_providers": {
    "tv": {
      "enabled": false
    }
  }
}
```

## How it works

A media provider (`opm.media.provider`) for OpenVoiceOS' OCP pipeline, that answers in
[mediavocab](https://github.com/TigreGotico/mediavocab).

| | Without ovos-skill-tv | With it |
|---|---|---|
| a station's own player | the page, as `webplayer//https://…` | the same, and "next" is the next channel |
| a stream | its own address, as a video | the television's own page |
| a film | its own address, as a video | with a title card, the announcer and subtitles |
| a channel of films | the film on now, from its beginning, and only that | the channel, by the clock, one film after the other |
| a film that has to be shown without its sound | not played | shown, without its sound |

With the skill the address is one of ours, such as `webplayer//tv/archive/space`, and the skill tells the screen what to show there. The
skill also tells which rooms have a screen, and which channels the house has; when it stops, the channels are played as they are again.

In a browser (Emkay), where there is no messagebus to connect to, the host gives it its bus with
`ovos_media_provider_tv.attach(bus)`. The bus messages are in
[docs/bus.yaml](https://github.com/emkay-voice/ovos-media-provider-tv/blob/main/docs/bus.yaml).

## Privacy

The picture comes straight from the station to the screen, so the station sees the device's internet address. When Emkay keeps to the
device ("local only"), nothing is found or played.

## Languages

ca-ES, da-DK, de-DE, en-US, es-ES, eu-ES, fr-FR, gl-ES, it-IT, nb-NO, nl-NL, pt-BR, pt-PT, sv-SE. Everything except English and Danish
is machine translated and not checked by native speakers – corrections are very welcome.

## Category

**Entertainment**

## Tags

#television #video #ocp #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-media-provider-tv/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen. That is the package; the
programmes belong to those who made them.
