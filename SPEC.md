# Build Buddy sources

Build Buddy doesn't know any shop or brand. The products and their instructions come
from **sources**: small Python packages that each know one catalogue (LEGO, IKEA …).
Install a source and Build Buddy can find its products – nothing else to set up.

## Making a source

A source is a class with an entry point in the group `ovos.build_buddy.source`:

```toml
[project.entry-points."ovos.build_buddy.source"]
ikea = "ovos_build_buddy_plugin_ikea:IkeaSource"
```

Build Buddy makes one object of it, with no arguments. It can subclass
`ovos_skill_build_buddy.sources.BuildSource`, or just have the same names:

| Name | What |
|---|---|
| `name` | Short and unique, like `"ikea"`. Used in messages and in the saved builds. |
| `browser_can_fetch` | `True` if `instructions()` and the PDFs work from a web page (CORS) – so Emkay in a browser can use it. |
| `find(query, lang)` | The products that fit what was said, best first: `[{"id", "name", "image"?}]`. `query` is the user's words, like `"billy"` or `"set 10266"`. |
| `get(id, lang)` | One product, `{"id", "name", "image"?}`, or `None`. |
| `instructions(id, lang)` | The instruction PDFs in order (a LEGO set can have several booklets): `[{"url", "title"?}]`. `[]` if there are none. |
| `warnings(text, lang)` | Safety warnings to say before starting, taken from the text of the first three pages (IKEA has them on page 2), in the user's language. `[]` if none. |

`lang` is a language code like `da-DK`. Exceptions are fine: Build Buddy logs them and
tries the next source.

## Starting a build from another skill

Other skills don't need to know the sources' code, only their name and the product id:

- `ovos.build_buddy.offer {source, id, name}` – "this is what the user might build".
  If the user then says "help me build it", Build Buddy starts it. Bricks sends it
  after "what can I build?".
- `ovos.build_buddy.start {source, id, name?}` – start now. Build Buddy answers with
  `ovos.build_buddy.start.response {started}`.

## What the user gets

- The first page on the screen (drawn with pypdfium2 where it is installed, else the
  page number and the product picture), and the warnings read aloud.
- While a build is open, "next", "back", "go to page 12", "which page?", "start over",
  "take a break" and "we're finished" go to Build Buddy first.
- Builds are kept on the device: "let's continue" goes back to the page you got to.
