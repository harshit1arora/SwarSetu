"""Offline, digest-pinned extraction from the team's rehearsal documents."""
import hashlib
import re
from zipfile import ZipFile

FILES = {
    "KB1_CASA_TD.pdf": "23d0edc009f3ec4916adfae6894db754de260c368f7f32d7e8db2816041ba61a",
    "KB2_Assets.pdf": "a4f9dc926055bd63abe43621e40c9ea7c31d4a282a24c8b00dd0079e0ced5103",
    "KB3_MF_HI_LI_3in1.pdf": "b070d3fca95f98e8ad8d714b74b4836b20e2ac743179b69a706d9c02c48fbdb4",
    "KB4_Rates_at_a_Glance.pdf": "827772dfb2397f894de452e54ce69afa9d2210f9c0aabda8f3e1bc316422cfeb",
}


def extract(archive):
    import pymupdf
    articles = {}
    with ZipFile(archive) as pack:
        for name, expected in FILES.items():
            raw = pack.read(name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"Review the new edition of {name} before importing")
            table = "SA"
            with pymupdf.open(stream=raw, filetype="pdf") as document:
                for page in document:
                    blocks = [b[4].strip() for b in page.get_text("blocks")]
                    for i, block in enumerate(blocks):
                        if not name.startswith("KB4"):
                            key, _, content = block.partition("\n")
                            if not re.fullmatch(r"[A-Z0-9]+-\d{2}", key):
                                continue
                            body = " ".join((content or blocks[i+1]).split())
                        else:
                            if block.startswith("Fixed deposits below"):
                                table = "FD"
                            elif block.startswith("Monthly payout fixed deposits"):
                                table = "MONTHLY"
                            elif block.startswith("Non-callable fixed"):
                                table = "NC"
                            elif block.startswith("Recurring deposits"):
                                table = "RD"
                            fields = block.splitlines()
                            if len(fields)<2 or not re.fullmatch(r"\d+\.\d+%[*^]?|–",fields[1]):
                                continue
                            key = table+":"+fields[0]
                            body = " | ".join(fields)
                        if key in articles:
                            raise ValueError(f"Duplicate fact {key}")
                        articles[key] = dict(topic="fact:"+key, en=body,
                            source=f"{name} · p.{page.number+1} · {key}",
                            version="Team rehearsal · 2026-12-11")
    return list(articles.values())
