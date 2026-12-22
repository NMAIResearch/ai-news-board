#!/usr/bin/env python3
"""article_evidence.py - per-article facts that replace the retired claim_type judgement.

Computes four countable properties from the cached article text, links and figure spans.
Nothing here is a judgement and nothing calls a model: every count points at spans or URLs
the reader can check.

  attribution     who the article's claims are attributed to, and how many of those
                  attributions are to a party to the claim itself
  primary_links   does a verified article element link to a filing, paper or docket
  figure_source   of the extracted figures, how many name a source in the same sentence
  claim_tier      claim-relative, from stake_map.json: the publisher's relationship to the
                  ENTITY the claim is about, not its domain type alone

It also records who owns each source (`ownership`), from stake_map.json: the publisher's
owner, or for a platform the platform's owner with the post's author kept apart, and the
deals of the owner and its parent, each naming the party that made it. The record is a
note beside the source. It never sets a tier.

⚠️ `claim_tier` needs `stake_map.json` to be curated. An unresolved publisher
relationship has no numeric claim tier.

  python3 article_evidence.py            # compute -> article_evidence.json
  python3 article_evidence.py --report   # summarise
  python3 article_evidence.py --check N  # print every span for item N, to audit by eye

Run after extract_spans.py, before build.py.
"""
import argparse
import json
import os
import re
import urllib.parse

from url_identity import canonical_url

HERE = os.path.dirname(os.path.abspath(__file__))
FEED = os.path.join(HERE, "feed_items.json")
SPANS = os.path.join(HERE, "article_spans.json")
TEXTS = os.path.join(HERE, "article_text.json")
STAKES = os.path.join(HERE, "stake_map.json")
OUT = os.path.join(HERE, "article_evidence.json")

# Domains whose documents are the record itself, not reporting about it.
PRIMARY_DOMAINS = (
    "sec.gov", "federalregister.gov", "regulations.gov", "ftc.gov", "justice.gov",
    "courtlistener.com", "supremecourt.gov", "uspto.gov", "nist.gov", "gao.gov",
    "gov.uk", "legislation.gov.uk", "ofgem.gov.uk", "parliament.uk",
    "europa.eu", "eur-lex.europa.eu", "arxiv.org", "doi.org", "zenodo.org",
    "nasa.gov", "bls.gov", "federalreserve.gov", "imf.org", "oecd.org", "iea.org",
)

ATTRIB = re.compile(
    r"\b(?:said|says|told|according to|confirmed|announced|wrote|claimed|"
    r"estimates?|reported|argues?|added|noted)\b", re.I)
# An attribution with no named human or organisation behind it.
UNNAMED = re.compile(
    r"\b(?:sources?|people familiar|insiders?|a person|someone|reports?|it is understood|"
    r"rumou?rs?|leaks?)\b", re.I)
SPOKES = re.compile(r"\b(?:a )?spokes(?:person|man|woman)\b", re.I)


def load(p, default=None):
    if not os.path.exists(p):
        return default or {}
    with open(p, encoding="utf-8") as handle:
        return json.load(handle)


def url_of(it):
    for s in it.get("sources", []):
        if s.get("url", "").startswith("http"):
            return s["url"]
    return ""


# Reuse the sentence splitter from extract_spans. Splitting on newlines here made every
# "sentence" a whole paragraph, so "the subject is named in this sentence" silently became
# "somewhere in this paragraph".
from extract_spans import evidence_text, sentences as sentences_of  # noqa: E402


# An entity value the tier and attribution logic must refuse to act on. Garbage in this
# field produces a confident tier on a subject that does not exist.
BAD_ENTITY = re.compile(
    r"^(none|null|n/?a|unknown|researchers?|scientists?|artists?|experts?|users?|"
    r"ai (?:startups?|researchers?|companies|industry)|startups?|the )\.?$", re.I)


def usable_entity(e):
    if not e or len(e) < 2 or BAD_ENTITY.match(e.strip()):
        return False
    return "." not in e or e.count(" ") > 0     # a bare domain is not an entity


def entity_aliases(entity, stakes):
    """Surface forms to look for when asking 'is the subject named in this sentence'."""
    if not entity:
        return []
    al = {entity, entity.split()[0]}
    al |= set(stakes.get("aliases", {}).get(entity, []))
    return [a for a in al if len(a) > 2]


def attribution(text, entity, stakes):
    """Attribution sentences, split by whether the subject of the claim is the source."""
    al = entity_aliases(entity, stakes)
    party, other, unnamed = [], [], []
    for sent, off in sentences_of(text):
        if not ATTRIB.search(sent) or len(sent) < 30:
            continue
        rec = {"sentence": sent[:300], "offset": off}
        if UNNAMED.search(sent) and not any(a in sent for a in al):
            unnamed.append(rec)
        elif al and (any(a in sent for a in al) or SPOKES.search(sent)):
            party.append(rec)
        else:
            other.append(rec)
    return party, other, unnamed


def link_kinds(links, entity, stakes):
    own = stakes.get("entity_domains", {}).get(entity, [])
    kinds = {"primary": [], "subject_own": [], "other": []}
    for u in links:
        net = urllib.parse.urlsplit(u).netloc.replace("www.", "").lower()
        if any(net == d or net.endswith("." + d) for d in PRIMARY_DOMAINS):
            kinds["primary"].append(u)
        elif any(net == d or net.endswith("." + d) for d in own):
            kinds["subject_own"].append(u)
        else:
            kinds["other"].append(u)
    return kinds


def claim_relative_tier(item, entity, stakes):
    """(tier, relationship, basis). An unresolved relationship has no numeric tier."""
    src = (item.get("sources") or [{}])[0]
    net = urllib.parse.urlsplit(src.get("url") or "").netloc.replace("www.", "").lower()
    owners = stakes.get("publisher_owner", {})
    owner = next((o for d, o in owners.items() if net == d or net.endswith("." + d)), None)
    if owner is None:
        return None, "unresolved", "publisher relationship to subject not recorded"
    if entity and owner.lower() == entity.lower():
        return 5, "publisher-is-subject", f"publisher is the subject ({owner})"
    held = stakes.get("stakes", {}).get(owner, [])
    if entity and any(entity.lower() == h.lower() for h in held):
        return 4, "owner-holds-stake", f"publisher owner {owner} holds a recorded stake in {entity}"
    return None, "unresolved", f"no recorded claim relationship between {owner} and {entity or 'the subject'}"


def domain_entry(net, table):
    """The value of `table` for host `net`: its own domain or a parent domain, as for tiers."""
    return next((v for d, v in table.items() if net == d or net.endswith("." + d)), None)


def recorded_owner_deal(deal, party, *, labelled):
    """A deal has a note and claim IDs, and its explicit party agrees with its group."""
    if not isinstance(deal, dict) or not isinstance(party, str) or not party:
        return False
    if deal.get("party", None if labelled else party) != party:
        return False
    note, claims = deal.get("note"), deal.get("claims")
    if not isinstance(note, str) or not note.strip():
        return False
    if not isinstance(claims, list) or not claims or not all(isinstance(item, str) and item.strip() for item in claims):
        return False
    if "announced_by" in deal:
        # An announcement is shown as its announcer's sentence, so the note has to open with that name.
        by = deal["announced_by"]
        if not isinstance(by, str) or not by.strip() or not note.startswith(f"{by} announced "):
            return False
    if "platforms" in deal:
        names = deal["platforms"]
        if not isinstance(names, list) or not names or not all(isinstance(n, str) and n.strip() for n in names):
            return False
    if "sources" not in deal:
        return True
    sources = deal["sources"]
    return (isinstance(sources, list) and len(sources) == len(claims)
            and all(isinstance(url, str) and url.startswith("https://") and len(url) > 8
                    for url in sources))


def source_ownership(item, stakes):
    """Who owns the item's source, from stake_map.json. A note beside the source, never a tier.

    An outlet or a self-published site: its owner, from `publisher_owner`. A platform: the
    platform and its owner, from `platform_owner`, with the author kept apart: the author as
    the source names it, else "not recorded". The parent above the owner comes from
    `owner_holder`. Each deal in `owner_deals` names the owner or parent in whose
    records it is listed. A deal shared by both is listed separately for each. A deal with `platforms` is listed only
    for a source on one of those platforms. `checked` is True where the source's
    domain is in `owner_checked`, so its owner rests on the owner check rather than on the
    board's earlier registry. A source with no recorded owner gets a record of None values,
    with `checked` False. claim_relative_tier reads none of the newer maps: a platform's
    owner is not the author, and a deal is not a stake.
    """
    src = (item.get("sources") or [{}])[0]
    net = urllib.parse.urlsplit(src.get("url") or "").netloc.replace("www.", "").lower()
    record = {"kind": None, "owner": None, "holder": None, "platform": None, "author": None,
              "deals": [], "checked": False}
    platform = domain_entry(net, stakes.get("platform_owner", {}))
    owner = None if platform else domain_entry(net, stakes.get("publisher_owner", {}))
    if platform:
        record.update(kind="platform", owner=platform["owner"], platform=platform["platform"],
                      author=src.get("author") or "not recorded")
    elif owner:
        record.update(kind="publisher", owner=owner)
    else:
        return record
    record["checked"] = any(net == d or net.endswith("." + d) for d in stakes.get("owner_checked", []))
    record["holder"] = stakes.get("owner_holder", {}).get(record["owner"])
    deals = stakes.get("owner_deals", {})
    if not isinstance(deals, dict):
        return record
    for org in dict.fromkeys((record["owner"], record["holder"])):
        entries = deals.get(org, [])
        if not isinstance(entries, list):
            continue
        seen = []
        for deal in entries:
            if (recorded_owner_deal(deal, org, labelled=False) and deal not in seen
                    and ("platforms" not in deal or record["platform"] in deal["platforms"])):
                seen.append(deal)
                record["deals"].append(dict(deal, party=org))
    return record


def canon(u):
    return canonical_url(u)


def story_chains(items, texts):
    """{url: {"cites": [...], "cited_by": [...]}} from one article linking to another.

    ⛔ An edge means A LINKS TO B. It does not mean A restates B, and the board must not say
    so. Absence of an edge says nothing either: a paywalled or link-averse outlet produces
    no edge whether or not it is reporting someone else's claim.

    Text similarity was measured and rejected: on 44 items, shared headline words found 1
    pair and shared outbound links 11 mostly incidental ones, while citation edges found 7,
    5 of them across tiers. A link is also checkable by clicking it.
    """
    url_of_item = {}
    for it in items:
        u = next((s["url"] for s in it.get("sources", []) if s.get("url")), "")
        if u:
            url_of_item[canon(u)] = it
    chains = {u: {"cites": [], "cited_by": []} for u in url_of_item}
    for u, it in url_of_item.items():
        text_record = texts.get(next(s["url"] for s in it["sources"] if s.get("url"))) or {}
        verified_links = text_record.get("links", []) if text_record.get("links_scope") == "article" else []
        links = {canon(x) for x in verified_links}
        for other in links & set(url_of_item):
            if other == u:
                continue
            tgt = url_of_item[other]
            chains[u]["cites"].append({
                "url": other, "name": tgt["sources"][0].get("name", ""),
                "tier": int(tgt["sources"][0]["source_tier"]),
                "entity": tgt.get("entity", ""), "headline": tgt.get("headline", "")})
            chains[other]["cited_by"].append({
                "url": u, "name": it["sources"][0].get("name", ""),
                "tier": int(it["sources"][0]["source_tier"]),
                "entity": it.get("entity", ""), "headline": it.get("headline", "")})
    return chains


def compute():
    items = load(FEED, {"items": []})["items"]
    spans, texts, stakes = load(SPANS), load(TEXTS), load(STAKES)
    chains = story_chains(items, texts)
    out = {}
    for it in items:
        u = url_of(it)
        rec, txt = spans.get(u) or {}, texts.get(u) or {}
        entity = it.get("entity", "")
        if not usable_entity(entity):
            entity = ""          # measures that need a subject report "unknown", not a guess
        body = evidence_text(txt.get("text", ""), u)
        party, other, unnamed = attribution(body, entity, stakes)
        verified_links = txt.get("links", []) if txt.get("links_scope") == "article" else []
        kinds = link_kinds(verified_links, entity, stakes)
        figs = rec.get("spans", [])
        attributed = [s for s in figs if ATTRIB.search(s["sentence"])]
        tier, relationship, basis = claim_relative_tier(it, entity, stakes)
        src = (it.get("sources") or [{}])[0]
        source_tier = int(src["source_tier"])
        out[u] = {
            "headline": it.get("headline", ""),
            "entity": entity,
            "entity_usable": bool(entity),
            "fetched": txt.get("status") == "ok" and bool(body.strip()),
            "attribution": {
                "to_subject": len(party), "to_others": len(other),
                "unnamed": len(unnamed),
                "spans": {"to_subject": party[:6], "to_others": other[:6],
                          "unnamed": unnamed[:6]},
            },
            "links": {k: len(v) for k, v in kinds.items()},
            "primary_link_examples": kinds["primary"][:4],
            "figures": {"total": len(figs), "with_named_source": len(attributed)},
            "source_type": src.get("source_type", "other"),
            "source_tier": source_tier,
            "claim_tier": tier,
            "claim_relationship": relationship,
            "tier_basis": basis,
            "ownership": source_ownership(it, stakes),
            "chain": chains.get(canon(u), {"cites": [], "cited_by": []}),
        }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(out, handle, indent=1, ensure_ascii=False)
    return out


def report(ev):
    ok = [v for v in ev.values() if v["fetched"]]
    print(f"articles: {len(ok)}/{len(ev)} fetched")
    # ⚠️ The subject/other split is only meaningful where the entity is usable. Reporting it
    # over all items would divide by a denominator that includes items with no subject.
    sub = [v for v in ok if v.get("entity_usable")]
    print(f"usable entity: {len(sub)}/{len(ok)}  "
          f"(the subject/other split below is over these only)\n")
    onlyself = [v for v in sub if v["attribution"]["to_subject"] and
                not v["attribution"]["to_others"]]
    noattrib = [v for v in ok if not any(v["attribution"][k]
                                         for k in ("to_subject", "to_others", "unnamed"))]
    print("ATTRIBUTION")
    print(f"  every attribution is to the subject of the claim: {len(onlyself)}/{len(sub)}")
    print(f"  no attributed statement found at all:             {len(noattrib)}/{len(ok)}")
    print(f"  articles citing unnamed sources:                  "
          f"{sum(1 for v in ok if v['attribution']['unnamed'])}/{len(ok)}")
    print("\nPRIMARY LINKS")
    withp = [v for v in ok if v["links"]["primary"]]
    print(f"  link to at least one primary document:            {len(withp)}/{len(ok)}")
    print(f"  link to the subject's own site:                   "
          f"{sum(1 for v in ok if v['links']['subject_own'])}/{len(ok)}")
    print("\nFIGURES")
    f = [v for v in ok if v["figures"]["total"]]
    tot = sum(v["figures"]["total"] for v in f)
    att = sum(v["figures"]["with_named_source"] for v in f)
    print(f"  figures: {tot}, of which {att} name a source in the same sentence "
          f"({100*att/tot:.0f}%)" if tot else "  no figures")
    ch = [v for v in ok if v.get("chain", {}).get("cites") or v.get("chain", {}).get("cited_by")]
    cross = [v for v in ok for c in v.get("chain", {}).get("cites", [])
             if c["tier"] != v["source_tier"]]
    print("\nSTORY CHAINS")
    print(f"  items in a citation chain:                        {len(ch)}/{len(ok)}")
    print(f"  citations that cross a tier:                      {len(cross)}")
    print("\nCLAIM RELATIONSHIP")
    bas = {}
    for v in ok:
        bas[v["tier_basis"].split("(")[0].strip()] = bas.get(
            v["tier_basis"].split("(")[0].strip(), 0) + 1
    for k, n in sorted(bas.items(), key=lambda t: -t[1]):
        print(f"  {n:3d}  {k}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--check", type=int, default=-1, help="print all spans for item N")
    a = ap.parse_args()
    ev = load(OUT) if (a.report or a.check >= 0) and os.path.exists(OUT) else compute()
    if a.check >= 0:
        v = list(ev.values())[a.check]
        tier = v.get("claim_tier")
        tier_text = f"claim tier {tier}" if tier else "claim relationship unresolved"
        print(f"{v['headline']}\n  entity: {v['entity']}  {tier_text} "
              f"({v['tier_basis']})")
        for k, sp in v["attribution"]["spans"].items():
            for s in sp:
                print(f"  [{k}] @{s['offset']}: {s['sentence'][:150]}")
        for u in v["primary_link_examples"]:
            print(f"  [primary link] {u}")
        return
    if a.report:
        return report(ev)
    report(ev)
    print(f"\nwritten: {OUT}")


if __name__ == "__main__":
    main()
