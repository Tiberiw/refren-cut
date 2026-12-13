# Editor

After Refrencut makes a clip, the author can open it in a CapCut-style editor and fine-tune everything the AI did. **Every edit the LLM can make, a human can make too**, and the other way round. Every change shows instantly in the preview.

The layout, colours and components follow `web_video_editor_ui_color_system.md`; sketches are in the design spec.

## The core idea: one project file

Each clip is one **project JSON** in `out/<job_id>/<clip_id>/project.json`. It is the single source of truth.

- The pipeline writes it: the planner picks moment, length and style; code expands that into the full project (shots, cuts, effects, look, captions).
- The editor changes the same JSON with pure edit functions (`packages/composition/src/edits.ts`) that snap and clamp exactly like the Python side (`validate_project`), using `shared/limits.json`.
- The Remotion composition only ever renders this JSON, in the Player (preview) and in the render service (MP4).

`project.v0.json` is the AI's original. Every save writes `project.v<N+1>.json` and `project.json`. Undo/redo is an in-browser history; "Reset to AI version" loads v0.

## Project JSON (shape)

All times in seconds; shot, effect and caption times are clip time. Paths are relative to `out/<job_id>/`. The exact type is `Project` in `packages/composition/src/types.ts` and `services/api/models.py`.

```json
{
  "version": 0, "job_id": "j1", "clip_id": "c1",
  "song_start": 47.21, "length": 30.0, "fps": 30, "width": 1080, "height": 1920,
  "part": "chorus", "style": "hype", "pack": "punch", "look": "punchy", "seed": 7,
  "caption_style": {"font": "Poppins ExtraBold", "highlight": "#FFE500", "text": "#FFFFFF", "outline": "#000000"},
  "adjustment": {"exposure": 0, "contrast": 0.15, "saturation": 0.1, "temperature": 0.05, "vignette": 0.2, "grain": 0.1},
  "shots": [
    {"id": "s1", "shot_ref": "concert-3", "clip_t": 0.0, "length": 1.94, "footage": "proxies/concert.mp4",
     "footage_start": 312.4, "footage_duration": 182.0, "speed": 1.0, "frame_blend": false,
     "crop_x": 0.42, "crop_y": 0.5, "punch": 0.12, "transition_in": "none"}
  ],
  "effects": [{"id": "e1", "t": 3.88, "type": "flash", "duration": 0.1, "intensity": 0.6}],
  "effects_enabled": {"punch_in": true, "flash": true, "whip": true, "shake": true, "build_zoom": true},
  "captions": [{"id": "l1", "words": [{"w": "ȚINE-MĂ", "start": 0.12, "end": 0.48}], "y": 0.72}],
  "audio": {"src": "song.wav", "fade_in": 0, "fade_out": 0.8},
  "markers": {"beats": [], "downbeats": [], "kicks": [], "snares": [], "vocal_peaks": [], "sections": []},
  "meta": {"reason": "...", "tiktok_caption": "...", "score": null, "ai_pick": false, "variant_of": null, "edited_by": "ai"}
}
```

## Layout

Five zones (desktop 16:9): header 48 px · left tool rail + drawer 280 px · centre 9:16 stage on `bg-void` · right inspector 320 px · bottom timeline 260 px.

- **Header:** undo / redo, clip title and song part, "1080p · 30fps", **Export** (the one gradient button: save, render, download). File menu: Save (Ctrl+S), Export, Make another version, Reset to AI version.
- **Timeline:** rows for video shots, captions, effects, and the song (purple waveform, yellow beat dots, section labels). Playhead = blue line with a yellow cap. Selected block = yellow frame + yellow trim handles. Magnet = beat snapping (on by default). Zoom slider.

## Controls (all in scope)

| Rail item | Drawer |
| --- | --- |
| Media | The job's shots, filtered by Gemini tags, sorted by score. Click or drag onto the selected clip = **Swap shot** |
| Audio | **Move moment** (other choruses/hooks, lyric line shown), **Length**, fade-in / fade-out toggles |
| Text | Caption font from the pool, colour presets + picker, safe-zone overlay |
| Transitions | Transition per cut: none / flash / whip / zoom |
| Effects | **Style** (calm / normal / hype; asks before overwriting hand edits), effects on/off per type |
| Speed | Speed inspector for the selected shot |
| Adjust | Colour **look** preset + sliders: exposure, contrast, saturation, temperature, vignette, grain |

**Inspector** (depends on what's selected)
- Shot: move crop (x/y), speed 0.5×–2× + frame-blend toggle, slip, nudge cut ±1 beat, punch-in strength
- Caption line: fix a word's text and timing
- Effect: intensity, duration, delete

**Where edits run.** Slider-type edits run in the browser (instant). Move moment, Length, Style, Reset and Make another version are server calls that return a new `project.json` (not saved until Save). Save sends the project to the API, which re-validates, writes the new version and re-renders the MP4 in the background; the Results card shows "updating" meanwhile.

**Chat on the Results screen.** The chat makes the same edits (moment, length, style, pack, look, colour sliders, effects on/off, fades, transitions, shot swap, caption style, TikTok caption, another version) through the server's edit code (`chat_ops.py` + `edits.save`), each message saved as a new version. Crop, speed, slip and caption word fixes stay in the editor.

**If the editor runs late,** drop in this order: speed-ramp curve presets, speed, slip, caption timing fix. Swap shot, move crop, effects, look and caption colours stay.

## Later (roadmap)

Overlay tracks (B-roll, textures, masks, blend modes), voiceover and SFX, free trim anywhere, full keyframe editor with easing per keyframe, speed ramp curves, freeze/reverse, aspect presets 16:9 / 1:1 / 4:5, 4K / 60 fps export, compare AI vs edited side by side, mobile layout.
