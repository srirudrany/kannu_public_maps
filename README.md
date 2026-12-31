# Kannu public maps

Indoor maps that help blind and low-vision people find their way with [Kannu](https://github.com/srirudrany/kannu). People share them from Kannu Map Maker, and each one is looked at by a person before it is added here.

**A map never replaces a cane, a guide dog or your own judgement.** Things move after a scan, and nobody here has walked through every place.

## What is here

[`index.json`](index.json) lists every map. Each has its own folder, `maps/<id>/`:

| File | What it holds |
|---|---|
| `map.json` | Name, version, date, who to credit, licence, and the size and checksum of each file. A location only if the person chose to share one. |
| `Map.bin` | What the phone needs to recognise the room: points with a description of what they look like, and the path that was walked while scanning. |
| `grid.json` | The floor plan: clear, blocked or not scanned. |
| `features.json` | Objects, doors and access points. |
| `places.json` | Named places and where to stand for them. |
| `room.jpg`, `room.json` | The floor plan as a drawing, and where it lies on the map. It isn't a photo. |

The exact form of each file is in [`schema/`](schema).

## Sharing or removing a map

See [CONTRIBUTING.md](CONTRIBUTING.md). To have a map removed, open an issue with its id. Please don't put private details in the issue, because issues are public too.

## Licence

The maps are shared under the [Open Database License 1.0](LICENSE) (ODbL). This is the short version, and the licence itself is what counts:

- **You may** use, copy, change and pass on the maps, also in products you sell.
- **Give credit.** Name “Kannu public maps” and the maker in the map's `credit`, and link to this licence.
- **Share alike.** If you make an improved version of the maps public, share it under the ODbL too.
- **Keep it open.** If you add technical locks, also offer a copy without them.

The ODbL covers the collection and each map as a set of data. The single things inside, such as one drawn floor plan or a name, are under the [Database Contents License 1.0](LICENSE-CONTENTS) (DbCL), which lets you reuse them almost freely. Both texts are the official ones, unchanged.
