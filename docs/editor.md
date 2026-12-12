# Editor

After Refrencut makes a clip, the author can open it in an editor and fine-tune everything the AI did. **Every edit the LLM can make, a human can make too**, and the other way round.

The full editor spec below describes a streamlined, mobile-friendly editor for fast-paced social edits. Today we build a web app, so touch gestures map to mouse and trackpad; a mobile version is roadmap.

## The core idea: one project file

Each clip is one **project JSON** in `out/<job_id>/<clip_id>/project.json`. It is the single source of truth.

- The pipeline writes it: the planner picks moment, length and style, code expands that into the full project (shots, cuts, effects, captions).
- The editor changes the same JSON, through the same functions the AI uses.
- The renderer only ever renders from this JSON.

`project.v0.json` is the AI's original. Every save gets a new number. "Undo", "Reset to AI version" and "Regenerate" are just versions of this file.

Every edit, human or AI, goes through the same snapping and limits: cuts snap to beat markers (unless snapping is off), effect values stay inside `editing-rules.md`.

## Project JSON (shape)

```json
{
  "clip_id": "c1",
  "song_start": 47.21,
  "length": 15.0,
  "export": {"width": 1080, "height": 1920, "fps": 30, "bitrate": "12M"},
  "aspect": "9:16",
  "style": "hype",
  "caption_style": {"font": "Anton", "highlight": "#FFE500", "text": "#FFFFFF", "outline": "#000000", "box": null},
  "adjustment": {"exposure": 0, "contrast": 0.1, "saturation": 0.05, "highlights": 0, "shadows": 0,
                 "temperature": 0.1, "vignette": 0.2, "grain": 0.1},
  "tracks": {
    "video": [
      {"id": "s1", "clip_t": 0.0, "length": 1.97, "footage": "concert.mp4", "footage_start": 312.4,
       "speed": {"type": "constant", "value": 1.0}, "reverse": false, "freeze_at": null, "frame_blend": false,
       "transform": {"x": 0.42, "y": 0.5, "scale": 1.0, "rotation": 0, "opacity": 1.0},
       "keyframes": [{"t": 0.0, "scale": 1.12, "ease": "ease-out"}, {"t": 0.3, "scale": 1.0}],
       "transition_in": {"type": "flash", "duration": 0.1}}
    ],
    "overlays": [
      {"id": "o1", "clip_t": 2.0, "length": 3.0, "src": "lightleak.mp4", "blend": "screen",
       "mask": {"type": "radial", "x": 0.5, "y": 0.5, "size": 0.6}, "transform": {"opacity": 0.6}}
    ],
    "audio": [
      {"id": "song", "src": "song.mp3", "start": 47.21, "volume": 1.0, "fade_in": 0, "fade_out": 0.3,
       "volume_keyframes": []}
    ],
    "captions": [{"text": "TONIGHT WE'RE", "words": [{"w": "TONIGHT", "start": 0.12, "end": 0.48}], "y": 0.72}],
    "effects": [{"t": 3.94, "effect": "shake", "duration": 0.2, "intensity": 0.4}]
  },
  "markers": {"beats": [], "downbeats": [], "kicks": [], "snares": [], "vocal_peaks": [], "chorus": [[0.0, 15.0]]},
  "meta": {"reason_ro": "...", "tiktok_caption_ro": "...", "edited_by": "ai", "version": 0}
}
```

## Full spec, mapped to Refrencut

Legend: **AI** = the pipeline already does or decides this · **Today** = in the hackathon editor panel · **Later** = roadmap.

### I. Timeline and multi-track

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Main video track + 2–3 overlay tracks (B-roll, cutouts, textures) | Main track only | Main track | Overlays |
| Audio tracks (music, voiceover, sound effects) | Song | Song | Voiceover, SFX |
| Frame-by-frame scrubbing (down to 1/60 s), zoomable timeline | — | Scrub at 30 fps | Frame-level zoom, 60 fps |
| Split and Ripple Delete | Cuts | Delete shot (gap closes) | Split anywhere |
| Beat-marker snapping on the waveform (drum hits, vocal cues) | Yes (allin1 + vocal peaks) | Yes | Manual markers |
| Trim handles | Cut times | Nudge cut ±1 beat | Free drag |
| Slip (move footage inside a fixed clip) | Picks footage start | Yes | — |

### II. Transform, framing, keyframes

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Aspect presets 9:16, 16:9, 1:1, 4:5 | 9:16 | 9:16 | All four |
| Safe-zone overlays (TikTok, Reels, Shorts) and 3×3 grid | Captions placed in safe zone | Overlay toggle | — |
| Drag / scale / rotate on canvas | Crop follows subject | Move crop per shot | On-canvas transform, pinch |
| Keyframes: position, scale, rotation, opacity | Punch-ins, zooms | Edit punch-in strength | Full keyframe editor |
| Easing: linear, ease-in, ease-out | Ease-out on punch-ins | — | Per keyframe |

### III. Speed and time

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Uniform speed 0.1×–10× (pitch toggle) | Speed-up up to 2× | Speed per shot 0.5×–2× | Full range. Pitch only matters for clip audio; footage is muted under the song |
| Speed ramp curves (Montage, Hero, Bullet) | — | — | Bezier presets |
| Optical flow / frame blending | Frame blend on speed-ups | On/off | Optical flow |
| Freeze frame, reverse | — | — | One tap |

### IV. Audio

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Waveform with peaks (snares, drops, vocal pauses) | Markers computed | Waveform + markers | High-res zoom |
| Audio extraction and stem separation | Vocal isolation (ElevenLabs) for alignment | — | Extract from video, stems in editor |
| Volume keyframes, fade in/out, ducking | Fade-out at clip end | Fade toggles | Volume keyframes |
| Voiceover recording | — | — | Mic button |

### V. Visual styling, compositing, text

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Colour sliders (exposure, contrast, saturation, highlights, shadows, temperature, vignette) on a project-wide adjustment layer | Grade preset applied last | Preset picker | Sliders |
| Blend modes (screen, multiply, overlay), masks (linear, radial, rectangle), AI cutout | — | — | Overlays + masks |
| Captions: fonts, background box, outline, word-by-word highlight | Yes, from given lyrics (aligned, not transcribed) | Word text/timing fix, font + colours from pool | Background box, animations |
| Transitions (cross dissolve, whip pan, flash, zoom) and burst effects (shake, chromatic aberration, motion blur) with duration and intensity sliders | Placed by the effects pass | Effects on/off per type | Per-event sliders, full library |

### VI. Export

| Feature | AI | Today | Later |
| --- | --- | --- | --- |
| Resolution 1080p / 4K, 30 / 60 fps, bitrate | 1080p 30 fps | 1080p download | 4K, 60 fps, bitrate |

### VII. Controls specific to Refrencut

These come from our AI pipeline and are not in the generic spec above:

- **Moment:** move the clip to another chorus or hook (snapped to downbeats, lyric line shown per option). *Today.*
- **Length:** 15 / 30 s. *Today.*
- **Style:** calm, normal, hype. Re-generates cut rhythm and effects; asks first if the user has hand-edited them. *Today.*
- **Shot swap** from the footage library, filtered by Gemini's tags (artist face, crowd, stage...) and sorted by score. *Today.*
- **Text:** edit the Romanian reason and the TikTok caption. *Today.*
- **AI actions:** "Regenerate this shot", "Regenerate this clip", "Make another version", "Reset to AI version". *Today: reset + make another version.*
- **Compare** AI version and edited version side by side. *Later.*

## Today's editor panel (hackathon)

A side panel next to each clip, no full timeline. About 2–3 hours, only after the pipeline works end to end:
1. Waveform with beat markers and the clip's cuts on it.
2. Shot list: **Swap shot**, **Nudge cut ±1 beat**, **Slip**, **Move crop**, **Speed**.
3. **Move moment**, **Length**, **Style**.
4. **Effects on/off** per type, **grade preset**, **fade-out** toggle.
5. **Captions:** fix a word, font + colours from the pool, safe-zone overlay.
6. **Re-render** (540p preview in seconds), **Download** (1080p), **Reset to AI version**.

## Build notes
- The renderer reads only `project.json`. Nothing in rendering may depend on the planner's raw answer.
- Every editor action is a small function that changes the JSON, then re-renders. The AI uses the same functions.
- Previews: 540×960, `-preset ultrafast`. Export: 1080×1920.
- Unknown fields in the JSON are ignored by the renderer, so we can add "Later" fields without breaking anything.
