"""Build the map data from the official Service-Public guides.

Input:  the data folder of https://github.com/youssef-khazal/fr-admin-assistant after its
        scripts build_corpus.py and embed.py have run (parsed guides, bge-m3 vectors, XML files).
Output: guides.json, links.json, paths.json and topics.json.

    python scripts/build_data.py ../fr-admin-assistant/data --out site

English topic names already present in the output folder's topics.json are kept.
"""
import argparse
import collections
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.manifold import TSNE

# "Situation" blocks are read automatically. These events also separate cases that a reader can
# choose between (sheet id -> groups of case titles, exactly as written in the XML).
CASES = {
    "F16507": [["La personne décédée était votre époux ou épouse", "La personne décédée était votre partenaire de Pacs",
                "La personne décédée était votre concubin ou concubine", "La personne décédée était votre père ou votre mère",
                "La personne décédée était votre enfant"]],
    "F14128": [["Je suis locataire", "Je suis propriétaire"]],
    "F2485": [["Vous êtes locataire", "Vous êtes propriétaire du logement que vous occupez"]],
    "F24610": [["Votre enfant est mineur", "Votre enfant est majeur"]],
    "F34635": [["Logement du Crous (logement social)", "Chambre meublée chez l'habitant", "Logement d'un propriétaire"]],
    "F39004": [["Contrat de professionnalisation", "Contrat d'apprentissage"]],
    "F37904": [["Pour un majeur", "Pour un mineur"]],
    "F17649": [["Vous avez des enfants", "Vous n'avez pas d'enfants"]],
}
TEXT_PARTS = ("Introduction", "Texte", "ListeSituations", "Questionnaire")


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def title_of(element):
    title = element.find("Titre")
    return clean("".join(title.itertext())) if title is not None else ""


def guide_vectors(data, index):
    """One unit vector per guide: the mean of the vectors of its passages."""
    passages = np.load(data / "index/chapter/bge-m3.npy")
    vectors = np.zeros((len(index), passages.shape[1]), "f4")
    with open(data / "index/chapter/chunks.jsonl", encoding="utf-8") as lines:
        for i, line in enumerate(lines):
            sheet = json.loads(line)["sheet"]
            if sheet in index:
                vectors[index[sheet]] += passages[i]
    return vectors / np.linalg.norm(vectors, axis=1)[:, None]


def layout(vectors, words):
    """Guides with similar meaning end up close together; overlapping dots are pushed apart."""
    reduced = PCA(50, random_state=0).fit_transform(vectors)
    xy = TSNE(2, perplexity=35, init="pca", learning_rate="auto", random_state=3, metric="cosine").fit_transform(reduced)
    xy -= (xy.max(0) + xy.min(0)) / 2
    xy *= 1000 / np.abs(xy).max()
    if np.ptp(xy[:, 0]) < np.ptp(xy[:, 1]):
        xy = xy[:, ::-1]
    radius = 2.0 + np.sqrt(np.array(words)) / 22
    for _ in range(60):
        delta = xy[:, None] - xy[None]
        dist = np.sqrt((delta ** 2).sum(2)) + 1e-6
        overlap = np.maximum(0, (radius[:, None] + radius[None]) * 1.05 - dist)
        np.fill_diagonal(overlap, 0)
        if overlap.max() < 0.05:
            break
        xy = xy + (delta / dist[..., None] * overlap[..., None] * 0.25).sum(1)
    return xy


def life_event(sheet_id, own, root, index):
    """Every guide a "Comment faire si" sheet links to, in text order, with the situations it belongs to."""
    found = []

    def walk(element, situation, chapter, cases):
        if element.tag == "Situation":
            situation, chapter = title_of(element), ""
        elif element.tag == "Chapitre":
            chapter = title_of(element)
        elif element.tag == "Cas":
            cases = cases + (title_of(element),)
        target = index.get(element.get("LienPublication") or "") if element.tag == "LienInterne" else None
        if target is not None and target != own:
            found.append((target, chapter, situation, cases))
        for child in element:
            walk(child, situation, chapter, cases)

    for part in root:
        if part.tag in TEXT_PARTS:
            walk(part, "", "", ())
    situations = list(dict.fromkeys(f[2] for f in found if f[2]))
    groups = ([situations] if len(situations) > 1 else []) + CASES.get(sheet_id, [])
    steps = []
    for target, chapter, situation, cases in found:
        choice = [next((k for k, option in enumerate(g) if option == situation or option in cases), -1) for g in groups]
        steps.append([target, chapter] + choice)
    unique = list(dict.fromkeys(map(tuple, steps)))
    return [own, groups, [list(s) for s in unique]]


def save(path, rows):
    path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n", encoding="utf-8")


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("data", type=Path)
    args.add_argument("--out", type=Path, default=Path("site"))
    args = args.parse_args()

    with open(args.data / "processed/sheets.jsonl", encoding="utf-8") as lines:
        sheets = [json.loads(line) for line in lines]
    sheets = sorted((s for s in sheets if s["type"] != "Recherche guidée"), key=lambda s: s["id"])  # search forms have no text
    index = {s["id"]: i for i, s in enumerate(sheets)}
    bodies = [" ".join({b["text"] for b in s["blocks"]}) for s in sheets]
    words = [len(b.split()) for b in bodies]
    vectors = guide_vectors(args.data, index)
    xy = layout(vectors, words)

    roots = [ET.parse(args.data / f"extracted/vosdroits/{s['id']}.xml").getroot() for s in sheets]
    links = set()
    for i, root in enumerate(roots):
        for element in root.iter("LienInterne"):
            j = index.get(element.get("LienPublication") or "")
            if j is not None and j != i:
                links.add((i, j))
    linked = collections.defaultdict(set)
    outgoing = collections.defaultdict(list)
    for a, b in sorted(links):
        outgoing[a].append(b)
        linked[a].add(b)
        linked[b].add(a)

    tfidf = TfidfVectorizer(strip_accents="unicode", min_df=2, max_df=0.15, token_pattern=r"[a-zA-ZÀ-ÿ]{3,}", sublinear_tf=True)
    weights = tfidf.fit_transform(bodies)
    terms = tfidf.get_feature_names_out()
    similar = vectors @ vectors.T
    np.fill_diagonal(similar, -1)

    areas = [a for a, _ in collections.Counter(s["theme"][0] for s in sheets if s["theme"]).most_common()]
    topics, topic_index, guides = [], {}, []
    for i, s in enumerate(sheets):
        key, topic = tuple(s["theme"][:2]), -1
        if len(key) == 2:
            if key not in topic_index:
                topic_index[key] = len(topics)
                topics.append([areas.index(key[0]), clean(key[1])])
            topic = topic_index[key]
        row = weights[i]
        keywords = " ".join(terms[j] for j in row.indices[np.argsort(-row.data, kind="stable")[:14]])
        near = [int(j) for j in np.argsort(-similar[i])[:14] if j not in linked[i]][:5]
        guides.append([s["id"], clean(s["title"]), clean(s["description"]), areas.index(s["theme"][0]) if s["theme"] else -1, topic,
                       words[i], s["modified"], round(float(xy[i, 0]), 1), round(float(xy[i, 1]), 1), keywords, near])

    old = args.out / "topics.json"
    english = {t[1]: t[2] for t in json.loads(old.read_text(encoding="utf-8")) if len(t) == 3} if old.exists() else {}
    topics = [t + [english[t[1]]] if t[1] in english else t for t in topics]
    events = [life_event(s["id"], i, roots[i], index) for i, s in enumerate(sheets) if "omment faire" in s["type"]]

    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "guides.json", guides)
    save(args.out / "links.json", [[a] + b for a, b in outgoing.items()])
    save(args.out / "paths.json", events)
    save(args.out / "topics.json", [[a] for a in areas] + topics)
    print(f"{len(guides)} guides, {len(links)} links, {len(topics)} topics, {len(events)} life events, {sum(words):,} words")


if __name__ == "__main__":
    main()
