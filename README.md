# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-build-buddy/main/icon.png' card_color='#9E9D24' width='50' height='50' style='vertical-align:bottom'/> Build Buddy

> **Concept** – an idea being tried out: built, but not yet used day to day.
> It may change a lot, or be dropped. Not in the Emkay store yet.

A build buddy for picture instructions – a LEGO® set, an IKEA bookcase. Say what
you're building, and Emkay finds the instructions and turns the pages for you
while your hands are busy. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

## Examples

- "Help me build LEGO 10266"
- "I'm putting together an IKEA Billy"
- "Next" · "Back" · "Go to step 12" · "Where was I?"
- "What parts are in the bag?" · "Show me the parts list"
- "Take a break" – and later "let's continue"

## How it works

The idea first: instructions for LEGO and IKEA are pictures, not text – so
there's nothing to read aloud. What a build buddy can do is the boring part:
find the right instructions, show one page at a time on the screen, turn
pages by voice, and remember where you got to.

- **Sources are plugins.** The skill itself knows nothing about LEGO or IKEA.
  Each source is its own plugin that can find a product and hand back its
  instructions (and a parts list and warnings, if it has them):
  - [ovos-build-buddy-plugin-lego](https://github.com/emkay-voice/ovos-build-buddy-plugin-lego)
  - [ovos-build-buddy-plugin-ikea](https://github.com/emkay-voice/ovos-build-buddy-plugin-ikea)

  Others can add more sources the same way.
- **Warnings are read aloud.** Where an instruction has text – like IKEA's
  "fasten to the wall so it can't tip over" – Emkay says it before you start.
- **Nothing is bundled.** Instructions belong to whoever made them. They are
  fetched from the maker's own site when you use them and kept only on your device.

## Settings

- Which sources are used
- Read warnings aloud: on/off

## Languages

The skill's own words are in every Emkay language. The instructions are
pictures, so they work in any language.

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
