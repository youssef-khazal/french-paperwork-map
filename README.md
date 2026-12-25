# All of French paperwork, in one picture

An interactive map of the 2,918 official guides of Service-Public, the French administration's information site, and of the 15,931 links between them.

**Live map: https://french-paperwork-map.netlify.app**

![The whole map: every light is one official guide, coloured by area](site/preview.jpg)

Each light is one guide. Guides about similar things sit close together. When you zoom in, the lights become sheets of paper with their titles.

## What you can do
- **Explore:** zoom, drag, click a light or a name. The camera flies along the links from guide to guide.
- **Search** in French or English. The matching guides light up while you type.
- **Follow a life event:** 22 official step-by-step guides (having a baby, moving, a death in the family...) drawn as paths. Choose your situation to keep only the guides that apply to it.
- **Connect two guides:** the shortest chain of links between any two.
- **See what changed:** the guides updated in 2026 light up in date order.
- Use it in French or English, on a computer or a phone.

| A guide and its links | From feeding pigeons to installing a jacuzzi |
|---|---|
| ![A guide opened on the map, with light running along its links](docs/images/guide.jpg) | ![A chain of six links between two guides](docs/images/chain.jpg) |

## What the map shows
| | |
|---|---|
| Guides | 2,918 (about 4 million words) |
| Links between guides | 15,931 |
| Largest area | Work and training: 616 guides, 21% |
| Most linked guide | Legal aid: 146 other guides point to it |
| Longest guide | Returning to France after living abroad: 52,530 words, every case included |
| Updated in 2026 | 1,351 guides, 46% (up to 25 October) |
| Becoming a parent | up to 76 guides, across 5 areas |
| Distance between two guides | 4 links on average, 10 at most, among the 2,814 guides that are connected to each other |

`python scripts/check_data.py` recomputes all of these numbers from the files in `site/`.

## How it works
1. **Text to numbers.** Every guide is cut into passages, and each passage is turned into a vector with [bge-m3](https://huggingface.co/BAAI/bge-m3). A guide is the average of its passages. This part comes from my earlier project, [Démarches FR](https://github.com/youssef-khazal/fr-admin-assistant), an assistant that answers questions from the same guides.
2. **Numbers to a map.** PCA (50 dimensions), then t-SNE, place the guides on a flat surface. Dots that overlap are pushed slightly apart.
3. **Links.** They are the links written in the guides themselves. "Connect two guides" follows them in either direction.
4. **Life events.** Each path follows the links of the official "Comment faire si" guide, in the order of its text. When you choose a situation, the guides that the text gives only for another situation are removed.
5. **Drawing.** One HTML page with WebGL 2, no framework and no build step. The camera uses the smooth zooming and panning of van Wijk and Nuij (2003).

## Limits
- Distances inside a neighbourhood mean something. Distances between far areas are only approximate, as always with t-SNE.
- 86 search forms that contain no guide text are left out.
- Word counts include every case described in a guide. One reader needs only a part of it.
- The English titles are unofficial automatic translations. The guides themselves are in French.
- The map is a snapshot of 25 October 2026. For any decision, read the official guide.

## Run it
```
python -m http.server 8000 --directory site
```
Then open http://localhost:8000.

To rebuild the data, set up [Démarches FR](https://github.com/youssef-khazal/fr-admin-assistant) (its scripts `build_corpus.py` and `embed.py`), then:
```
pip install -r requirements.txt
python scripts/build_data.py ../fr-admin-assistant/data --out site
```
A new export can add guides and topics that have no English title yet.

## Files
```
site/       the page and its data: this folder is what is online
scripts/    build_data.py (makes the data), check_data.py (recomputes every number above)
```

## Data and licence
Data: "Fiches pratiques et ressources de Service-Public.gouv.fr Particuliers", DILA, export of 25 October 2026, from [data.gouv.fr](https://www.data.gouv.fr/datasets/fiches-pratiques-et-ressources-de-service-public-gouv-fr-particuliers), under the Licence Ouverte 2.0. See [`DATA_LICENSE.md`](DATA_LICENSE.md).

This is an independent project. It is not affiliated with or endorsed by the French administration.

Code: MIT licence. Fonts: Familjen Grotesk and Instrument Sans, SIL Open Font License 1.1.
