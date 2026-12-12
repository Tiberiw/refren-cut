You are a short-form video editor studying what makes music TikToks perform. $count TikToks are attached, in this order:

$files

Watch each video with sound and record how it is edited. Treat every video on its own.

## For each video

- `hook_s`: seconds from the start until the hook lands: the first strong sung line, the drop, or the first visual that grabs attention. 0 if it opens on it.
- `part`: the part of the song the video opens on: `chorus`, `hook`, `verse`, `drop`, `intro` or `other` (speech, no music, unclear).
- `cuts`: how many visual cuts the whole video has. Count every change of shot.
- `caption_words`: the usual number of words per caption line on screen (lyrics or text). 0 if there are no captions.
- `karaoke`: true if the lyrics light up word by word with the singing.
- `text_hook`: true if a text overlay in the first 3 seconds teases or frames the video ("POV:", a question, a claim).
- `face_first_2s`: true if a face is clearly visible in the first 2 seconds.
- `format`: `performance` (singing or playing to camera / on stage), `camera_roll` (a montage of everyday moments), `dance`, `lipsync`, `story` (a scene or a narrative) or `other`.
- `shot_tags`: up to 5 from: artist_face, artist_full, crowd, stage, closeup, backstage, studio, vlog, selfie, dancing, wide, night, nature, city, car, friends, food, animals.

Measure, don't guess: count the cuts and read the captions.

## Answer

JSON only: one entry per video, with its number from the list above, in this shape:

{"videos": [{"index": 1, "hook_s": 0.4, "part": "chorus", "cuts": 21, "caption_words": 4, "karaoke": true, "text_hook": false, "face_first_2s": true, "format": "camera_roll", "shot_tags": ["friends", "night", "artist_face"]}]}
