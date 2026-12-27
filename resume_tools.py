"""Local file tools and hybrid passage retrieval for the demo corpus."""

import os
import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
import chromadb
from rank_bm25 import BM25Okapi

ROOT = Path("data/resumes")


def list_files():
    return sorted(
        p.name for p in ROOT.glob("C[0-9][0-9][0-9].md") if not p.is_symlink()
    )


def read_file(name):
    if name not in list_files():
        raise ValueError("Unknown resume")
    return (ROOT / name).read_text(encoding="utf8")


def search_files(term):
    return [
        name for name in list_files() if term.casefold() in read_file(name).casefold()
    ]


def get_file_metadata(name):
    return {"filename": name, "bytes": len(read_file(name).encode())}


def write_report(body):
    path = Path("reports/shortlist.md")
    path.parent.mkdir(exist_ok=True)
    path.write_text(body, encoding="utf8")
    return path


def profiles():
    result = {}
    for file in list_files():
        lines = read_file(file).splitlines()
        fields = dict(line.split(": ", 1) for line in lines[1:] if ": " in line)
        result[file[:-3]] = {
            "name": lines[0].lstrip("# "),
            "role": fields["Role"],
            "years": int(fields["Experience"].split()[0]),
            "skills": fields["Skills"].split(", "),
            "projects": [line for line in lines if line.startswith("Project:")],
            "lines": lines,
        }
    return result


def tokens(s):
    return re.findall(r"[\w.]+", s.lower())


class Index:
    def __init__(self, people=None):
        self.people = profiles() if people is None else people
        self.search_resumes = lru_cache(maxsize=64)(self.search_resumes)
        self.docs = {
            f"{cid}:{n}": line
            for cid, p in self.people.items()
            for n, line in enumerate(p["lines"], 1)
            if line.startswith(("Skills:", "Project:", "Experience:"))
        }
        if not self.docs:
            raise ValueError("Run python generate_resumes.py first")
        self.bm = BM25Okapi([tokens(t) for t in self.docs.values()])
        client = (
            chromadb.PersistentClient(path="storage/chroma")
            if people is None
            else chromadb.EphemeralClient()
        )
        version = sha256(str(self.docs).encode()).hexdigest()[:16]
        self.collection = client.get_or_create_collection(
            "resumes-" + version, metadata={"hnsw:space": "cosine"}
        )
        if self.collection.count() != len(self.docs):
            self.collection.upsert(
                ids=list(self.docs), documents=list(self.docs.values())
            )

    # Limit cached searches to the lifetime of this index.
    def search_resumes(self, query):
        # Fuse ranks, retaining the best passage for every applicant.
        hits = self.collection.query(
            query_texts=[query], n_results=len(self.docs), include=["distances"]
        )["ids"][0]
        scores = {key: 1 / (60 + i) for i, key in enumerate(hits, 1)}
        lexical = dict(zip(self.docs, self.bm.get_scores(tokens(query))))
        for i, key in enumerate(sorted(lexical, key=lexical.get, reverse=True), 1):
            if lexical[key] > 0:
                scores[key] += 1 / (60 + i)
        result = {}
        for key in sorted(scores, key=scores.get, reverse=True):
            cid, line = key.split(":")
            result.setdefault(cid, f"{cid}.md L{line} · {self.docs[key]}")
        return result


if __name__ == "__main__":
    index = Index()
    print(
        len(index.people),
        index.collection.count(),
        len(index.search_resumes("React TypeScript")),
    )
