# Sharing a map

## With Kannu Map Maker

1. Open your map and choose **Save**, then **Everyone**.
2. Read what will be shared. The location is left out unless you turn it on.
3. Choose the name to be credited with, and agree to share the map under the [Open Database License](LICENSE), and its contents under the [Database Contents License](LICENSE-CONTENTS).
4. Sign in to GitHub with the short code the app shows and reads out.
5. Choose **Send for review**. The app makes your own copy of this repository, adds your map to it and opens a pull request.

A person looks at it before it is added. A pull request can be seen by everyone **from the moment you send it**, not only after it is accepted.

## Before you share

- Share only places you have the right to share. For someone else's home or workplace, ask them first.
- Look at the floor plan and the names. No photos, video or colours from your scan are shared, only a drawing. `Map.bin` holds number patterns that let a phone recognise the room. They aren't pictures, but experts may be able to guess some of what was there from them.
- Don't use people's names for places. “Office 3” is better than “Asha's office”.
- Copies may remain after a map is removed, because anyone can download or fork it.

## Rules the check applies

- One map for each pull request, and only files inside its own folder below `maps/`.
- Exactly the seven files listed in the README. `Map.bin` up to 50 MB, `room.jpg` up to 5 MB, the others up to 1 MB each.
- `map.json` says `ODbL-1.0`, `DbCL-1.0` and who to credit.
- `room.jpg` holds only the drawn floor plan, without camera or place information.
- Sizes and checksums match `map.json`, and names contain no hidden characters.

To run it yourself, commit your map on a branch and use `python3 scripts/check_maps.py pr --base main --head HEAD`.
