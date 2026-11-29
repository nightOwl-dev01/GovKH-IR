"""Metadata enrichment (proposal 8.6): rules first, a language model for the remainder, then relations and status.

Every enriched value records its origin in sources.meta_source so it can be audited.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from datetime import date

from psycopg.types.json import Jsonb

from . import config, db
from .text import normalize
from govkh_crawler.classify import _NUM_CODE, _NUM_EN, _NUM_KM, classify_doc_type, extract_date, extract_doc_number

LEGAL_SUBTYPES = {"law", "royal_decree", "sub_decree", "prakas", "decision", "circular", "instruction", "order",
                  "notification", "constitution", "international_treaty"}
HEAD = 2500

# GDT's catalogue puts number, date and validity in the link text:
#   "<row> <number> <day month year> <title> KH <status>"
_GDT = re.compile(r"^\d+\s+(?P<num>.+?)\s+(?P<date>\d{1,2}\s+\S+\s+\d{4})\s+(?P<title>.+?)\s+(?:KH|EN)\s+(?P<status>\S.*)$")
_GENERIC_TITLE = re.compile(r"^(?:[\w\-]+\.(?:pdf|docx?|xlsx?)|\(?download here\)?\.?|GDCE Website|ទាញយក.*|សូមចុចទីនេះ.*|\d+)$", re.I)

_PREAMBLE = re.compile(r"បានឃើញ|បានទ្រង់យល់|យោង|Having seen|Seen the|Referring|Pursuant", re.I)

_REL_KEYS = [
    ("repeals", re.compile(r"និរាករណ៍|លុបចោល|ទុកជាមោឃៈ|repeal|abrogat|annul", re.I)),
    ("amends", re.compile(r"វិសោធនកម្ម|កែប្រែ|កែសម្រួល|amend", re.I)),
    ("implements", re.compile(r"អនុវត្ត|implement", re.I)),
]


def num_key(num: str) -> str:
    """Comparable form of a document number; '' when it is too generic to identify one instrument."""
    k = re.sub(r"[\s.​]", "", normalize(num)).lower().strip("/-")
    return k if len(k) >= 6 and re.search(r"\d", k) and re.search(r"[^\d/\-]", k) else ""


_EMBEDDED_YEAR = re.compile(r"/\d{4}/|(?:19|20)\d{2}")  # NS/RKM/1215/015 carries MMYY; some codes carry the year


def ident_key(num: str, issue_date: date | None) -> str:
    """Key that identifies one instrument. Most numbers restart every year ("189 អនក្រ.បក" exists in 2009, 2016 and
    2023), so the year is part of the key unless the number already carries it (Royal Kram "នស/រកម/1215/015")."""
    k = num_key(num)
    if not k:
        return ""
    if _EMBEDDED_YEAR.search(re.sub(r"\s", "", normalize(num))):
        return k
    return f"{k}@{issue_date.year}" if issue_date else ""


_CITED_YEAR = re.compile(r"ឆ្នាំ\s*((?:19|20)\d{2})|\b((?:19|20)\d{2})\b")
_CLAUSE = re.compile(r"\n|(?:^|\s)[-•]\s|។|;")  # preamble lines are "- បានឃើញ ..." bullets


_TYPE_BEFORE = [("sub_decree", re.compile(r"អនុក្រឹត្យ|sub-?\s?decree", re.I)),
                ("royal_decree", re.compile(r"ព្រះរាជក្រឹត្យ|royal\s+decree", re.I)),
                ("prakas", re.compile(r"ប្រកាស|prakas|proclamation", re.I)),
                ("circular", re.compile(r"សារាចរ|circular", re.I)),
                ("decision", re.compile(r"សេចក្[តដ]ីសម្រេច|decision", re.I)),
                ("instruction", re.compile(r"សេចក្[តដ]ីណែនាំ|instruction", re.I)),
                ("notification", re.compile(r"សេចក្[តដ]ីជូនដំណឹង|notification", re.I))]


def _cited_type(text: str, start: int, number: str) -> str:
    """Instrument type of a citation: from its issuer code ("អនក្រ" = sub-decree) or the word just before "លេខ"."""
    if "អនក្រ" in number:
        return "sub_decree"
    before = text[max(0, start - 25):start]
    return next((t for t, rx in _TYPE_BEFORE if rx.search(before)), "")


def _cited_year(text: str, end: int) -> int | None:
    """The year in the citation's own date ("... លេខ 60 អនក្រ.បក ចុះថ្ងៃទី 12 ខែ មិថុនា ឆ្នាំ 2007"), if stated."""
    after = text[end:end + 90]
    cut = re.search(r"លេខ|\bNo\.|\n", after)
    m = _CITED_YEAR.search(after[:cut.start()] if cut else after)
    return int(m.group(1) or m.group(2)) if m else None


_KIND = [("kram", re.compile(r"(?:នស|NS)\s*/\s*(?:រកម|RKM)", re.I), {"law", "constitution", "international_treaty"}),
         ("kret", re.compile(r"(?:នស|NS)\s*/\s*(?:រកត|RKT)", re.I), {"royal_decree"}),
         ("subdecree", re.compile(r"អនក្រ|ANK", re.I), {"sub_decree"})]


def number_fits(num: str, subtype: str) -> bool:
    """A Royal Kram number belongs to a law, a Royal Kret number to a royal decree, an អនក្រ number to a sub-decree.
    A number taken from the text whose type contradicts the document is usually an instrument cited in its preamble."""
    for _, rx, subtypes in _KIND:
        if rx.search(num):
            return subtype in subtypes
    return True


def title_number(title: str) -> str:
    """The document's own number from its title. A number after "ស្តីពី"/"on" belongs to the instrument the title
    is about ("អនុក្រឹត្យស្តីពីការកែសម្រួលមាត្រា៨ នៃអនុក្រឹត្យលេខ ១២៨"), not to this document."""
    head = re.split(r"ស្[តដ]ីពី|\bon\s", title, maxsplit=1)[0]
    return extract_doc_number(head)


def _cited_in_title(num: str, title: str) -> bool:
    """True when `num` is the number of the instrument the title is about, not this document's own number."""
    if title_number(title):
        return False
    parts = re.split(r"ស្[តដ]ីពី|\bon\s", title, maxsplit=1)
    cited = extract_doc_number(parts[1]) if len(parts) == 2 else ""
    a, b = re.match(r"\d+", normalize(num)), re.match(r"\d+", normalize(cited)) if cited else None
    return bool(a and b and a.group(0).lstrip("0") == b.group(0).lstrip("0"))


def _status_from_gdt(s: str) -> str:
    if s.startswith("សុពលភាព"):
        return "amended" if "និរាករណ៍" in s or "វិសោធន" in s else "in_force"
    if "និរាករណ៍" in s:
        return "repealed"
    return "unknown"


def _valid(d: str) -> date | None:
    try:
        v = date.fromisoformat(d)
    except (ValueError, TypeError):
        return None
    return v if date(1953, 1, 1) <= v <= date.today() else None


def rules(con) -> Counter:
    stats: Counter = Counter()
    for r in con.execute("""SELECT source_id, doc_number, doc_subtype, title, meta_source->>'doc_number' AS src FROM sources
                            WHERE meta_source->>'doc_number' IN ('title_rule', 'text_rule', 'collection')""").fetchall():
        if _cited_in_title(r["doc_number"], r["title"]) or (r["src"] != "collection" and not number_fits(r["doc_number"], r["doc_subtype"])):
            con.execute("""UPDATE sources SET doc_number = '', meta_source = meta_source - 'doc_number'
                           WHERE source_id = %s""", (r["source_id"],))
            stats["rule_number_rejected_type"] += 1
    rows = con.execute(
        """SELECT s.source_id, s.site_id, s.title, s.doc_type, s.doc_subtype, s.doc_number, s.issue_date, s.status,
                  s.file_type, s.meta_source, left(d.extracted_text, %s) AS head
           FROM sources s LEFT JOIN documents d USING (source_id)""", (HEAD,)
    ).fetchall()
    for r in rows:
        upd, src = {}, dict(r["meta_source"])
        title, head = r["title"], (r["head"] or "").replace("\f", "\n")
        if r["site_id"] == "gdt" and (m := _GDT.match(title)):
            upd["title"] = m["title"].strip()
            st = _status_from_gdt(m["status"])
            if st != "unknown":
                upd["status"], src["status"] = st, "catalog"
            if not r["doc_number"]:
                upd["doc_number"], src["doc_number"] = normalize(m["num"]), "catalog"
            title = upd["title"]
        legal = r["doc_type"] == "legal_instrument" or r["doc_subtype"] in LEGAL_SUBTYPES
        # the instrument's own number and date come before the preamble, which cites other instruments
        own = _PREAMBLE.split(head[:1500], maxsplit=1)[0][:600]
        if not r["doc_number"] and "doc_number" not in upd:
            n = title_number(title) or (extract_doc_number(own) if legal and r["file_type"] != "html" else "")
            if n and num_key(n) and number_fits(n, upd.get("doc_subtype", r["doc_subtype"])) and not _cited_in_title(n, title):
                upd["doc_number"], src["doc_number"] = n, "title_rule" if title_number(title) else "text_rule"
        if not r["issue_date"]:
            d = _valid(extract_date(title)) or (_valid(extract_date(own)) if legal and r["file_type"] != "html" else None)
            if d:
                upd["issue_date"], src["issue_date"] = d, "title_rule" if _valid(extract_date(title)) else "text_rule"
        if r["doc_subtype"] == "other" and r["file_type"] != "html":
            c = classify_doc_type(title) or classify_doc_type(head[:200])
            if c:
                fam, sub = c
                upd["doc_type"], upd["doc_subtype"], src["doc_type"] = fam, sub, "text_rule"
        if upd:
            sets = ", ".join(f"{k} = %s" for k in upd)
            con.execute(f"UPDATE sources SET {sets}, meta_source = %s WHERE source_id = %s", (*upd.values(), Jsonb(src), r["source_id"]))
            for k in upd:
                stats[f"rule_{k}"] += 1
    return stats


# -- language model for what the rules missed -------------------------------------------
_PROMPT = """You extract metadata from the first page of a Cambodian government document.
Return JSON with keys: title (the document's own title in its original language, max 200 chars, "" if unclear;
include the subject line - the "ស្តីពី…" / "អំពី…" / "on …" part - not just the type word such as "សេចក្តីសម្រេច"),
doc_number (official number such as "123 អនក្រ.បក" or "NS/RKM/0196/18", "" if none),
issue_date (YYYY-MM-DD in the Gregorian calendar, "" if not stated),
doc_subtype (one of: law, royal_decree, sub_decree, prakas, decision, circular, instruction, order, notification,
constitution, international_treaty, report, form, procedure, fee_schedule, press_release, other).
Use only what the text states. Do not guess."""


def llm(con, limit: int | None = None) -> Counter:
    """Fill title / number / date / subtype for file documents the rules could not describe."""
    from .llm import client as llm_client
    from concurrent.futures import ThreadPoolExecutor
    client = llm_client()
    dup_titles = {r["title"] for r in con.execute(
        "SELECT title FROM sources GROUP BY site_id, title HAVING count(*) >= 4").fetchall()}
    rows = con.execute(
        """SELECT s.source_id, s.title, s.doc_number, s.issue_date, s.doc_subtype, s.meta_source, left(d.extracted_text, 1800) AS head
           FROM sources s JOIN documents d USING (source_id)
           WHERE s.file_type <> 'html' AND d.parse_status IN ('ok', 'ocr') AND NOT (s.meta_source ? 'llm')
           ORDER BY s.source_id"""
    ).fetchall()
    todo = [r for r in rows if r["title"] in dup_titles or _GENERIC_TITLE.match(r["title"].strip())
            or (r["doc_subtype"] in LEGAL_SUBTYPES | {"other"} and (not r["doc_number"] or not r["issue_date"]))][:limit]

    def ask(r):
        for attempt in range(5):
            try:
                res = client.chat.completions.create(
                    model=config.LLM_MODEL, temperature=0, response_format={"type": "json_object"},
                    messages=[{"role": "system", "content": _PROMPT},
                              {"role": "user", "content": f"Link text: {r['title']}\n\nFirst page:\n{r['head']}"}])
                out = json.loads(res.choices[0].message.content)
                if isinstance(out, list):  # the model sometimes wraps the object in a list
                    out = out[0] if out and isinstance(out[0], dict) else {}
                return r, out if isinstance(out, dict) else {"error": "not a JSON object"}
            except Exception as e:
                if "429" in str(e) and attempt < 4:  # rate limit: back off and retry
                    time.sleep(15 * (attempt + 1))
                    continue
                return r, {"error": str(e)[:100]}  # not marked as done, so a later run asks again

    stats: Counter = Counter()
    with ThreadPoolExecutor(4) as pool:
        for i, (r, out) in enumerate(pool.map(ask, todo), 1):
            src = dict(r["meta_source"])
            src["llm"] = config.LLM_MODEL
            upd = {}
            if "error" in out:
                stats["llm_error"] += 1
                continue
            t = str(out.get("title") or "").strip()
            if t and (r["title"] in dup_titles or _GENERIC_TITLE.match(r["title"].strip())):
                upd["title"], src["title"] = t[:300], "llm"
            n = str(out.get("doc_number") or "").strip()
            # accept a number only if it literally occurs on the page (guards against invention)
            if n and not r["doc_number"] and re.sub(r"\s", "", normalize(n)) in re.sub(r"\s", "", normalize(r["head"])):
                upd["doc_number"], src["doc_number"] = n[:80], "llm"
            d = _valid(str(out.get("issue_date") or ""))
            if d and not r["issue_date"]:
                upd["issue_date"], src["issue_date"] = d, "llm"
            sub = out.get("doc_subtype")
            if r["doc_subtype"] == "other" and sub in LEGAL_SUBTYPES | {"report", "form", "procedure", "fee_schedule"}:
                fam = ("legal_instrument" if sub in LEGAL_SUBTYPES - {"notification"} else "announcement" if sub == "notification"
                       else "report" if sub == "report" else "procedure" if sub == "procedure" else "form_fee")
                upd["doc_subtype"], upd["doc_type"], src["doc_type"] = sub, fam, "llm"
            sets = ", ".join(f"{k} = %s" for k in upd)
            con.execute(f"UPDATE sources SET {sets + ', ' if sets else ''}meta_source = %s WHERE source_id = %s",
                        (*upd.values(), Jsonb(src), r["source_id"]))
            for k in upd:
                stats[f"llm_{k}"] += 1
            if i % 50 == 0:
                con.commit()
                print(f"enrich llm {i}/{len(todo)} {dict(stats)}", flush=True)
    stats["llm_asked"] = len(todo)
    return stats


# -- relations and status -----------------------------------------------------------------
def relations(con) -> Counter:
    """amends / repeals / implements / references from phrases that cite another instrument's number.

    A citation resolves to a target only by number plus year (from the citation's own date) or by a number that
    carries its year; a bare number shared by several instruments is skipped. Citations inside the preamble
    ("- បានឃើញ ...", "Having seen ...") are references: an amend/repeal word there belongs to the cited
    instrument's own title, not to the citing document."""
    stats: Counter = Counter()
    by_key: dict[str, list[str]] = defaultdict(list)    # identity key -> sources
    by_num: dict[str, list[str]] = defaultdict(list)    # bare number key -> sources (any year)
    loose: dict[tuple, list[str]] = defaultdict(list)   # (digits, year, subtype) for numbers stored without a code
    for r in con.execute(
            """SELECT source_id, doc_number, issue_date, doc_subtype FROM sources
               WHERE doc_number <> '' AND dup_of IS NULL AND NOT meta_source ? 'number_conflict'""").fetchall():
        if k := ident_key(r["doc_number"], r["issue_date"]):
            by_key[k].append(r["source_id"])
            by_num[num_key(r["doc_number"])].append(r["source_id"])
        d = re.match(r"\d+", normalize(r["doc_number"]))
        if d and r["issue_date"] and r["doc_subtype"] in LEGAL_SUBTYPES:
            loose[(d.group(0).lstrip("0"), r["issue_date"].year, r["doc_subtype"])].append(r["source_id"])
    con.execute("DELETE FROM doc_relations WHERE evidence LIKE 'phrase:%'")
    rows = con.execute(
        """SELECT s.source_id, s.doc_number, s.issue_date, s.title, s.doc_subtype, left(d.extracted_text, 60000) AS body
           FROM sources s JOIN documents d USING (source_id)
           WHERE (s.doc_type = 'legal_instrument' OR s.doc_subtype IN ('notification', 'instruction', 'circular'))
             AND d.parse_status IN ('ok', 'ocr') AND s.dup_of IS NULL"""
    ).fetchall()
    order = {"repeals": 0, "amends": 1, "implements": 2, "references": 3}
    can_amend = {"law", "royal_decree", "sub_decree", "prakas", "decision", "constitution"}
    rank = {"constitution": 5, "law": 4, "royal_decree": 3, "sub_decree": 2, "prakas": 1, "decision": 1}
    subtype_of = {r["source_id"]: r["doc_subtype"] for r in con.execute("SELECT source_id, doc_subtype FROM sources").fetchall()}
    for r in rows:
        own = num_key(r["doc_number"])
        own_digits = (re.match(r"\d+", normalize(r["doc_number"])) or re.match(r"", "")).group(0).lstrip("0")
        text = normalize(r["title"] + "\n" + r["body"])
        # pass 1: every citation of a known number, resolved by its own year where the citation states one
        cites = []
        resolved: dict[str, list[str]] = {}  # bare key -> targets, from any dated citation in this document
        for rx in (_NUM_KM, _NUM_EN, _NUM_CODE):
            for m in rx.finditer(text):
                k = num_key(m.group(1)) or m.group(1).strip()
                if k == own:
                    continue
                d = re.match(r"\d+", m.group(1))
                if d and own_digits and d.group(0).lstrip("0") == own_digits and m.start() < len(r["title"]):
                    continue  # the document's own number in its title
                if _EMBEDDED_YEAR.search(re.sub(r"\s", "", m.group(1))):
                    t = by_key.get(k, [])
                elif (y := _cited_year(text, m.end())) is not None:
                    t = by_key.get(f"{k}@{y}", [])
                    if not t and d and (typ := _cited_type(text, m.start(), m.group(1))):
                        t = loose.get((d.group(0).lstrip("0"), y, typ), [])
                else:
                    t = None
                if t is None and k not in by_num:
                    continue
                if t:
                    resolved.setdefault(k, t)
                cites.append((k, m, t))
        # pass 2: an undated mention reuses the year from a dated mention of the same number in this document;
        # a bare number that never gets a year counts only when the corpus has a single instrument with it
        found: dict[tuple[str, str], str] = {}
        for k, m, t in cites:
            if t is None:
                t = resolved.get(k) or (by_num[k] if len(by_num.get(k, [])) == 1 else [])
            if not t or len(t) > 2:
                stats["citation_unresolved_or_not_in_corpus"] += 1
                continue
            bounds = list(_CLAUSE.finditer(text, max(0, m.start() - 400), m.start()))
            clause = text[bounds[-1].end() if bounds else max(0, m.start() - 400):m.start()]
            nxt = _CLAUSE.search(text, m.end(), m.end() + 160)
            tail = text[m.end():nxt.start() if nxt else m.end() + 160]
            if _PREAMBLE.search(clause):
                rel = "references"  # "- បានឃើញ ..." lines cite; an amend word there is the cited instrument's title
            else:
                # after the number, stop where the cited instrument's own title starts
                window = clause[-90:] + " " + re.split(r"ស្[តដ]ីពី|\bon\s+the\b|\bon\s+[A-Z]", tail, maxsplit=1)[0]
                rel = next((name for name, key in _REL_KEYS if key.search(window)), "references")
                in_title = m.start() <= len(r["title"])
                if rel in ("amends", "repeals") and r["doc_subtype"] not in can_amend:
                    rel = "references"  # a notification reporting a decision to amend does not amend
                elif rel == "implements" and (not in_title or re.search(r"ពន្យារ|postpon|extend", r["title"], re.I)):
                    rel = "references"  # body "អនុវត្ត" is mostly "follow the procedure of"; "postpone applying X" is not implementing
            for target in t:
                if target == r["source_id"]:
                    continue
                trel = rel
                if trel in ("amends", "repeals") and rank.get(r["doc_subtype"], 0) < rank.get(subtype_of.get(target), 0):
                    trel = "references"  # a lower instrument cannot amend a higher one (a prakas does not amend a sub-decree)
                found.setdefault((target, trel), f"phrase:{clause[-50:]} {m.group(1)} {tail[:40]}"[:200])
        best: dict[str, tuple[str, str]] = {}  # strongest relation per target
        for (target, rel), ev in found.items():
            if target not in best or order[rel] < order[best[target][0]]:
                best[target] = (rel, ev)
        for target, (rel, ev) in best.items():
            con.execute("INSERT INTO doc_relations VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (r["source_id"], target, rel, ev))
            stats[f"rel_{rel}"] += 1
    return stats


def status(con) -> Counter:
    """repealed / amended when a later instrument in the corpus says so; the catalogue's own status is kept.
    Statuses derived from relations are reset first, so a relation that no longer exists stops affecting status."""
    con.execute("""UPDATE sources SET status = 'unknown', meta_source = meta_source - 'status'
                   WHERE meta_source->>'status' = 'relation'""")
    n = con.execute(
        """UPDATE sources t SET status = x.st, meta_source = meta_source || jsonb_build_object('status', 'relation')
           FROM (SELECT r.to_source_id, CASE WHEN bool_or(r.relation = 'repeals') THEN 'repealed' ELSE 'amended' END AS st
                 FROM doc_relations r JOIN sources f ON f.source_id = r.from_source_id JOIN sources t2 ON t2.source_id = r.to_source_id
                 WHERE r.relation IN ('repeals', 'amends')
                   AND (f.issue_date IS NULL OR t2.issue_date IS NULL OR f.issue_date >= t2.issue_date)
                 GROUP BY r.to_source_id) x
           WHERE t.source_id = x.to_source_id AND coalesce(t.meta_source->>'status', '') <> 'catalog'"""
    ).rowcount
    return Counter({"status_from_relations": n})


# -- cross-site duplicates and number conflicts ------------------------------------------------
ARCHIVE_SITES = {"odc_laws"}  # same rule as the crawler: the issuer's own site wins over the archive copy
_TITLE_NOISE = re.compile(r"[\s\u200b()（）\-–.,:;\"'“”]")


def duplicates(con) -> Counter:
    """The same instrument hosted by two sites: identical title (>= 15 characters after cleaning), same issue date,
    same family, different sites. MinHash misses these because one copy is a text layer and the other is OCR.
    The archive copy (or the shorter text) gets dup_of; its URL is added to the kept record's alternate_urls."""
    con.execute("UPDATE sources SET dup_of = NULL WHERE dup_of IS NOT NULL")
    rows = con.execute(
        """SELECT s.source_id, s.site_id, s.title, s.issue_date, s.doc_type, s.doc_number, s.canonical_url,
                  length(coalesce(d.extracted_text, '')) AS chars
           FROM sources s LEFT JOIN documents d USING (source_id)
           WHERE s.doc_type = 'legal_instrument' AND s.issue_date IS NOT NULL""").fetchall()
    groups: dict[tuple, list] = defaultdict(list)
    for r in rows:
        t = _TITLE_NOISE.sub("", normalize(r["title"]))
        if len(t) >= 15:
            groups[(t, r["issue_date"])].append(r)
    stats: Counter = Counter()
    for members in groups.values():
        if len({m["site_id"] for m in members}) < 2:
            continue
        members.sort(key=lambda m: (m["site_id"] in ARCHIVE_SITES, -m["chars"], m["source_id"]))
        keep, rest = members[0], members[1:]
        keys = {num_key(m["doc_number"]).split("/")[-1] for m in members if num_key(m["doc_number"])}
        if len(keys) > 1:
            stats["duplicate_number_mismatch"] += 1
        for m in rest:
            con.execute("UPDATE sources SET dup_of = %s WHERE source_id = %s", (keep["source_id"], m["source_id"]))
            con.execute("""UPDATE sources SET alternate_urls = alternate_urls || to_jsonb(%s::text)
                           WHERE source_id = %s AND NOT alternate_urls ? %s""",
                        (m["canonical_url"], keep["source_id"], m["canonical_url"]))
            stats["duplicates"] += 1
    return stats


def number_conflicts(con) -> tuple[Counter, list[dict]]:
    """Two different instruments with the same identity key (number + year) cannot both be right. Numbers that came
    from a catalogue get meta_source.number_conflict (kept for display, ignored for relations) and listed
    for a manual check; nothing is guessed."""
    con.execute("UPDATE sources SET meta_source = meta_source - 'number_conflict' WHERE meta_source ? 'number_conflict'")
    rows = con.execute(
        """SELECT source_id, site_id, doc_number, issue_date, title, meta_source->>'doc_number' AS src FROM sources
           WHERE doc_number <> '' AND dup_of IS NULL""").fetchall()
    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        if k := ident_key(r["doc_number"], r["issue_date"]):
            groups[k].append(r)
    out, stats = [], Counter()
    for k, members in groups.items():
        titles = {_TITLE_NOISE.sub("", normalize(m["title"]))[:40] for m in members}
        if len(members) < 2 or len(titles) < 2 or len({m["issue_date"] for m in members}) < 2:
            continue
        stats["number_conflicts"] += 1
        for m in members:
            if m["src"] in ("collection", "catalog"):
                con.execute("""UPDATE sources SET meta_source = meta_source || '{"number_conflict": true}'
                               WHERE source_id = %s""", (m["source_id"],))
                stats["numbers_flagged"] += 1
        out.append({"key": k, "members": [{x: str(m[x]) for x in ("source_id", "site_id", "doc_number", "issue_date", "title")}
                                          for m in members]})
    return stats, out


def run(llm: bool = False, limit: int | None = None) -> dict:
    out: Counter = Counter()
    with db.connect() as con:
        out += rules(con)
        con.commit()
        if llm:
            out += globals()["llm"](con, limit)
            con.commit()
        out += duplicates(con)
        st, conflicts = number_conflicts(con)
        out += st
        rep = config.DATA / "reports"
        rep.mkdir(parents=True, exist_ok=True)
        (rep / "number_conflicts.json").write_text(json.dumps(conflicts, ensure_ascii=False, indent=1), encoding="utf-8")
        out += relations(con)
        out += status(con)
        out.update({f"status_{r['status']}": r["n"] for r in con.execute("SELECT status, count(*) n FROM sources GROUP BY 1").fetchall()})
    return dict(out)
