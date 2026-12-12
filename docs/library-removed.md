# Footage removed from `library/footage/` (12 Dec, ~17:45)

The demo footage went from 53 to **41 files**. Delete these 12 from your own `library/footage/` so both laptops run the same job (`library/` is gitignored, so git doesn't sync it):

```text
20241019_171424.mp4
20250607_175543.mp4
20260528_100535.mp4
20260608_205716.mp4
20260826_195158.mp4
20261016_154742.mp4
VID-20260124-WA0011.mp4
VID-20260130-WA0000.mp4
VID-20261103-WA0013.mp4
VID_20250907_234937_525.mp4
VID_74710723_014530_698.mp4
received_1411832433930375.mp4
```

From the repo root (bash):

```bash
cd library/footage && rm -f 20241019_171424.mp4 20250607_175543.mp4 20260528_100535.mp4 20260608_205716.mp4 \
  20260826_195158.mp4 20261016_154742.mp4 VID-20260124-WA0011.mp4 VID-20260130-WA0000.mp4 VID-20261103-WA0013.mp4 \
  VID_20250907_234937_525.mp4 VID_74710723_014530_698.mp4 received_1411832433930375.mp4
```

Your `out/cache/` doesn't need cleaning: entries are keyed by file content, so the deleted files' entries are just never used.
