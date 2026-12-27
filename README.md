# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-build-buddy/main/icon.png' card_color='#9E9D24' width='50' height='50' style='vertical-align:bottom'/> Build Buddy

> **Alpha** – built and being tried out, not yet used day to day. It may
> still change a lot.

A build buddy for picture instructions – a LEGO® set, an IKEA bookcase. Say what
you're building, and Emkay finds the instructions and turns the pages for you
while your hands are busy. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

## Examples

- "Help me build set 10266"
- "Help me build a Billy" · "I'm putting together a Malm"
- "Next" · "Back" · "Go to page 12" · "Which page am I on?" · "Start over"
- "Take a break" – and later "let's continue"
- "What am I building?"
- "We're finished"
- After "what can I build?" in [Bricks](https://github.com/emkay-voice/ovos-skill-bricks): "help me build it"

## How it works

The idea first: instructions for LEGO and IKEA are pictures, not text – so
there's nothing to read aloud. What a build buddy can do is the boring part:
find the right instructions, show one page at a time on the screen, turn
pages by voice, and remember where you got to.

- **Sources are plugins.** The skill itself knows nothing about LEGO or IKEA.
  Each source is its own plugin that can find a product and hand back its
  instruction PDFs (and warnings, if it has them):
  - [ovos-build-buddy-plugin-lego](https://github.com/emkay-voice/ovos-build-buddy-plugin-lego)
  - [ovos-build-buddy-plugin-ikea](https://github.com/emkay-voice/ovos-build-buddy-plugin-ikea)

  Others can add more sources the same way – see [SPEC.md](SPEC.md).
  When a few products fit what you said, they're shown to choose from: say
  "the second" or tap one.
- **Pages by voice.** While a build is open, "next", "back", "go to page 12",
  "which page?", "take a break" and "we're finished" go to Build Buddy first,
  so they don't start music or anything else. Big LEGO sets have several
  booklets: "next" on the last page goes on to the next booklet.
- **Warnings are read aloud.** Where the first pages have text – like IKEA's
  "fasten to the wall so it can't tip over" – Emkay says it before you start.
- **Where you got to is kept.** Builds are saved on the device, so a big build
  can wait until tomorrow: "let's continue" goes back to the page you got to.
- **Other skills can start a build** with `ovos.build_buddy.start`, or offer
  one with `ovos.build_buddy.offer` – Bricks does after "what can I build?".
  See [docs/bus.yaml](docs/bus.yaml).
- **Nothing is bundled.** Instructions belong to whoever made them. They are
  fetched from the maker's own site when you use them and kept only on your device.

### Pages on the screen

![A page of IKEA's BILLY and LEGO's Robo Explorer, drawn by Build Buddy](docs/pages.png)

On a normal OpenVoiceOS, install `ovos-skill-build-buddy[pages]` and the page
itself is drawn on the screen (with [pypdfium2](https://pypi.org/project/pypdfium2/)).
Without it, Build Buddy says the page number and shows the product, so you
follow along in the paper booklet.

In Emkay in a browser, the makers' sites don't let a web page fetch their
instructions. With an [Emkay Home](https://github.com/emkay-voice/emkay-home) in the
house that has Build Buddy and its sources, the Emkay borrows that part: the house
finds the instructions and draws the pages (over
[ovos-PHAL-plugin-peers](https://github.com/emkay-voice/ovos-PHAL-plugin-peers)), and the
build and the page you got to stay on the Emkay. Without a house, it tells you it can't.

In a house, each Emkay has its own build on the screen: "next" in the living room
doesn't turn the page in the bedroom.

## Settings

In the control panel: whether the warnings are read aloud.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-build-buddy.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `read_warnings` | `true` | Say the safety warnings from the instructions before the first page |

For example, to go straight to the first page:

```json
{
  "read_warnings": false
}
```

OpenVoiceOS makes the file the first time the skill runs: add your line inside its `{ }` and keep
the rest. Changes work at once.

LEGO and IKEA are plugins with no settings of their own: install one to have it
(`pip install ovos-build-buddy-plugin-lego`), uninstall it to be rid of it.

## Languages

All of Emkay's languages: Catalan, Danish, Dutch, English, French, Galician,
German, Italian, Norwegian, Portuguese (Brazil and Portugal), Basque, Spanish
and Swedish. English and Danish are written by hand; the others are machine
translated and not yet read through by native speakers – corrections are very
welcome, through [OVOS Localize](https://openvoiceos.github.io/ovos-localize/)
or as an issue here. The instructions are pictures, so they work in any language.

## Category
**Productivity**

## Tags
#instructions #assembly #lego #ikea #diy

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-build-buddy/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

LEGO® is a trademark of the LEGO Group, and IKEA is a trademark of Inter IKEA
Systems B.V. Neither sponsors, authorises or endorses this skill.
