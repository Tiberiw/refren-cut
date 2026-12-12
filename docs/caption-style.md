# Caption style: font and colours

The user chooses the caption font and colours **before** the job starts, on the New job screen. The LLM never picks them. Every clip of a job uses the same style, so the set looks like one artist's brand.

## What the user picks

| Setting | How | Default |
| --- | --- | --- |
| Font | Dropdown from the font pool, each option shown in its own font with Romanian sample text | Poppins ExtraBold |
| Highlight colour | Colour of the word being sung (karaoke fill) | `#FFE500` yellow |
| Text colour | Colour of words not sung yet | `#FFFFFF` white |
| Outline colour | Border around the letters, for readability on any footage | `#000000` black |

Colours are chosen with a colour picker widget (shadcn popover with a picker and a hex input field), or by clicking a preset. Any valid hex works, so code and tests can set them directly too.

## Font pool

Only fonts from `fonts/fonts.json` are allowed. They all contain ă â î ș ț and render correctly in ffmpeg. Never add a font without checking it has ș and ț (comma-below). Righteous, Russo One and Titan One fail this check.

| Font | Good for |
| --- | --- |
| Anton | Hype, club, urban |
| Bebas Neue | Hype, club, modern |
| Kanit Black | Urban, trap |
| Archivo Black | Pop, urban, bold |
| Poppins ExtraBold | Pop, upbeat, clean (default) |
| Poppins Black | Pop, upbeat, clean |
| Bangers | Fun, party |
| Rubik Mono One | Electronic, retro (very wide, keep lines short) |
| Abril Fatface | Dramatic, manele, elegant |
| DM Serif Display | Ballad, classy |
| Lobster / Pacifico | Romantic, summer, chill |
| Playwrite RO | Handwritten, romantic, chill (variable font, renders at Regular 400) |

Each entry in `fonts.json` has a `size` that already looks right at 1080×1920. Use it instead of one size for all fonts.

## Colour presets

Shown as clickable swatches above the picker. Picking one fills all three colours, and the user can still change any of them.

| Preset | Highlight | Text | Outline |
| --- | --- | --- | --- |
| Classic | `#FFE500` | `#FFFFFF` | `#000000` |
| Neon | `#39FF14` | `#FFFFFF` | `#000000` |
| Hot pink | `#FF2D95` | `#FFFFFF` | `#000000` |
| Ice | `#00E5FF` | `#FFFFFF` | `#001018` |
| Gold | `#FFC94A` | `#FFF6E0` | `#2A1A00` |
| Clean | `#FFFFFF` | `#BBBBBB` | `#000000` |

## Live preview

Next to the controls, show a 9:16 box with a frame from the footage (or a dark background) and one sample line, e.g. `ȚINE-MĂ APROAPE`, with the first word in the highlight colour. It updates as the user changes font or colours. This preview is plain HTML/CSS using the same font files (`@font-face` from `fonts/`), not an ffmpeg render.

## API shape

Sent with the create-job request:

```json
{
  "caption_style": {
    "font": "Poppins ExtraBold",
    "highlight": "#FFE500",
    "text": "#FFFFFF",
    "outline": "#000000"
  }
}
```

The backend rejects an unknown font or a non-hex colour with a clear error, and falls back to the defaults if `caption_style` is missing.

## Rendering rules

- Pass the pool folder to ffmpeg: `ass=clip.ass:fontsdir=<repo>/fonts`. Fonts then work without being installed on the laptop.
- The ASS style `Fontname` must be the font's exact `family` from `fonts.json`.
- **ASS colours are written backwards.** Format is `&H00BBGGRR`, not RGB. `#FFE500` becomes `&H0000E5FF`. Convert in one helper function and test it once with a red colour; if red shows up blue, the order is wrong.
- In karaoke lines, ASS `PrimaryColour` = highlight (sung), `SecondaryColour` = text (not sung yet), `OutlineColour` = outline.
- Keep outline width ~6–7 px at 1080×1920, so captions stay readable on bright footage whatever colours the user picks.
- "Make another version" and re-renders reuse the job's caption style. Changing the style re-renders captions only, without re-planning.
