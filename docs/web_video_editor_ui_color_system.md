# UI & Visual Design System: Web Video Editor

**Aesthetic Direction:** Dark, minimal, modern, "artist" feel—tailored for a desktop web browser workspace (16:9 widescreen). Built around deep charcoal surfaces, rich purple and deep cobalt blue accents, and crisp neon yellow micro-highlights with strict single-color rules for interactive elements.

---

## I. Color System (Desktop Dark Mode)

The palette establishes spatial hierarchy across the three-pane web layout without introducing chromatic glare around the video preview.

| Role | Token Name | HEX Code | RGB / Opacity | Usage & Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Canvas Backdrop** | `bg-void` | `#0B0B0E` | `rgb(11, 11, 14)` | Deepest backdrop behind the `9:16` vertical preview stage to maintain color accuracy. |
| **Workspace Panels** | `bg-panel` | `#121217` | `rgb(18, 18, 23)` | Media library, right-hand inspector panel, and multi-track timeline background. |
| **Elevated Header / Cards** | `bg-surface` | `#1A1A22` | `rgb(26, 26, 34)` | Top navigation bar, media thumbnails, and effect blocks on the timeline. |
| **Interactive Controls** | `bg-control` | `#24242E` | `rgb(36, 36, 46)` | Inactive pills, slider tracks, and secondary icon buttons. |
| **Hairline Border** | `border-subtle` | `#2C2C38` | `rgba(255, 255, 255, 0.08)` | `1px` structural dividers separating panels, tracks, and grid lines. |
| **Primary Text / Icons** | `text-primary` | `#F4F4F6` | `rgb(244, 244, 246)` | Active labels, icons, and primary timecode readouts. |
| **Secondary Text** | `text-muted` | `#8A8A98` | `rgb(138, 138, 152)` | Inactive tool labels, frame numbers, and subtle metadata. |
| **Primary Brand Purple** | `accent-purple` | `#6E3AFF` | `rgb(110, 58, 255)` | Active left-sidebar tool indicator, active preset outlines, and audio waveform fill. |
| **Deep Cobalt Blue** | `accent-blue` | `#1E40AF` | `rgb(30, 64, 175)` | Playhead vertical line, velocity curve stroke, and slider active progress fill. |
| **Brand Button Gradient** | `grad-export` | `#6E3AFF` → `#1E40AF` | `135deg linear-gradient` | Exclusive clean purple-to-deep-blue gradient for the primary **Export** CTA button. |
| **Micro-Accent Yellow** | `accent-yellow` | `#FFD60A` | `rgb(255, 214, 10)` | High-contrast precision highlights: selected clip full border, playhead cap, beat dots, and active toggle thumb. |

---

## II. Spatial Screen Architecture (Desktop Web Layout)

The browser viewport is structured into a **4-zone non-overlapping workstation** optimized for mouse precision and keyboard shortcuts:

```text
+---------------------------------------------------------------------------------------------------+
|  [V]  File  Edit  Tools  View   [Undo] [Redo]      CHORUS_FAST_CUT_V1  [1080p 60fps v]  [Export ^] | <-- 1. Top Header Bar
+--------+----------------------+-------------------------------------------+-----------------------+
| Media  |                      |                                           | SPEED RAMP (VELOCITY) |
| Audio  |   [Media Thumbnails] |              +-------------+              |                       |
| Text   |                      |              |             |              |   [Bezier Curve Box]  |
| Trans. |   CHORUS_01.mp4      |              | 9:16 STAGE  |              |                       |
| Effects|   CHORUS_02.mp4      |              |  (Grid On)  |              |  [Normal] [Hero] ...  |
| [Speed]|   DROP_03.mp4        |              |             |              |                       |
| Adjust |                      |              +-------------+              |  Speed   ----o----    |
|        |                      |        [Play]  00:04.12 / 00:15.00        |  Smooth  [   (o) ]    |
+--------+----------------------+-------------------------------------------+-----------------------+
|  [Play] [Pause]  00:04.12                                                    [Magnet] [Lock] [-o+]| <-- 3. Timeline Toolbar
+---------------------------------------------------------------------------------------------------+
|  00:00           00:02           00:04 (Yellow Cap)      00:06           00:08           00:10    |
|  [  Clip 1  ][=========== DROP_03 (Full Yellow Selection Rim) ===========][  Clip 3  ]            | <-- 4. Multi-Track
|  [ STB_FLASH ]                 [ FX: GLITCH ]              [ TEXT: "RUN IT" ]                     |     Timeline
|  [ ~~~~~ Audio Waveform (Purple) + Beat Markers (Yellow Dots) ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~ ]    |
+---------------------------------------------------------------------------------------------------+
```

1. **Top Navigation Bar (`48px` height):** App mark, menu items (*File, Edit, Tools, View*), undo/redo history, centered project title with resolution/FPS selector, and the primary **Export** button on the far right.
2. **Left Tool Rail & Asset Drawer (`280px` width):** Vertical icon rail (*Media Library, Audio, Text, Transitions, Effects, Speed, Adjust*) paired with a clean 2-column media bin.
3. **Center Preview Stage (Flexible width):** Houses the `9:16` vertical frame inside a `16:9` safe-zone frame grid, with playback transport controls and timecode docked directly underneath.
4. **Right Inspector Panel (`320px` width):** Context-sensitive parameter editor (e.g., *Speed Ramp Velocity Curve*, preset pills, speed slider, and optical flow toggle).
5. **Bottom Multi-Track Timeline (`260px` height):** Full-width timeline featuring magnetic beat snapping, zoom controls, video track, FX/text overlay track, and audio waveform track.

---

## III. Strict Component & Color Rules

To preserve a clean, modern, and distraction-free aesthetic, every interactive component adheres to strict single-color boundaries:

### 1. Single-Color Button Discipline
* **No Multi-Color Collisions:** Individual buttons, pills, and badges must never mix contrasting accent colors (e.g., no yellow corners or yellow icons inside purple/blue buttons).
* **Primary CTA (`Export`):** Uses exclusively the clean `grad-export` (`#6E3AFF` to `#1E40AF`) gradient with crisp `#F4F4F6` white text and icon—zero yellow accents.
* **Preset & Tool Pills (`Normal`, `Hero`, `Bullet`):**
  * *Inactive State:* Solid `#24242E` fill with `#8A8A98` text.
  * *Active State:* Solid `#1A1A22` fill with a uniform `1.5px` `#6E3AFF` (purple) border and `#F4F4F6` text.

### 2. Selected Clip Framing (Full Yellow)
* **Selected Video Clip (`DROP_03`):** Surrounded entirely by a uniform `2px` solid `#FFD60A` (neon yellow) bounding frame and solid yellow left/right trim handles—completely eliminating any blue borders or dual-color rims.
* **Unselected Clips:** Clean `1px` `#2C2C38` hairline border.

### 3. Minimalist Toggle Switches
* **Off / Inactive State:** Pill track in pure matte black (`#0B0B0E`) with a `1px` `#2C2C38` border and a neutral medium-grey circular thumb (`#6E6E7A`).
* **On / Activated State:** Pill track remains pure matte black (`#0B0B0E`) with a subtle `#2C2C38` border, while the circular thumb shifts right and illuminates in solid neon yellow (`#FFD60A`).

### 4. Precision Sliders & Curve Controls
* **Speed & Adjustment Sliders:**
  * *Track:* `3px` horizontal bar in `#24242E`, filled from the left up to the handle in deep cobalt blue (`#1E40AF`).
  * *Thumb Handle:* `14px` solid `#FFD60A` circle.
  * *Floating Value Badge:* Solid `#FFD60A` pill positioned above the thumb with high-contrast dark `#0B0B0E` bold typography (`+180%`).
* **Velocity Bezier Curve:**
  * *Curve Line:* `2px` smooth stroke in deep cobalt blue (`#1E40AF`) with a subtle translucent blue area gradient underneath.
  * *Control Nodes:* `8px` circular anchor points in solid `#FFD60A`.

### 5. Timeline Playhead & Beat Markers
* **Playhead:** `1.5px` vertical indicator line in deep cobalt blue (`#1E40AF`) topped with a solid `#FFD60A` scrub cap on the time ruler.
* **Audio Waveform & Beats:** Waveform rendered in translucent purple (`rgba(110, 58, 255, 0.45)`), with detected snare/bass transients marked by crisp `6px` solid `#FFD60A` dots along the centerline.