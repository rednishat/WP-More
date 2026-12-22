import urllib.request, urllib.error, json, re, os, datetime
SITE = os.environ["SITE_URL"].rstrip("/")
def get(u):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "site-snapshot"})
        return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.read().decode("utf-8", "ignore")
def snapshot():
    out = {"site": SITE}
    d = json.loads(get(SITE + "/wp-json/")); out["name"] = d.get("name"); out["description"] = d.get("description")
    for kind in ["posts", "pages"]:
        items, page = [], 1
        while page <= 100:
            raw = ""
            for _ in range(3):
                raw = get(f"{SITE}/wp-json/wp/v2/{kind}?per_page=100&page={page}&_fields=slug,title,modified,date,link&orderby=id&order=asc")
                if raw: break
            if not raw: raise SystemExit(f"fetch failed {kind} page {page}, aborting")
            batch = json.loads(raw)
            if not isinstance(batch, list) or not batch: break
            for p in batch:
                items.append({"slug": p.get("slug"), "title": p.get("title", {}).get("rendered"),
                              "modified": p.get("modified"), "date": p.get("date"), "link": p.get("link")})
            page += 1
        out[kind] = sorted(items, key=lambda x: x["slug"] or "")
    for sm in ["/sitemap_index.xml", "/sitemap.xml", "/wp-sitemap.xml"]:
        raw = get(SITE + sm)
        if "<loc>" in raw:
            out["sitemap_urls"] = sorted(re.findall(r"<loc>([^<]+)</loc>", raw)); break
    return out
new = snapshot()
old = json.load(open("snapshot.json")) if os.path.exists("snapshot.json") else {}
if old == new:
    print("no changes"); raise SystemExit
lines = []
for kind in ["posts", "pages"]:
    o = {p["slug"]: p for p in old.get(kind, [])}; n = {p["slug"]: p for p in new.get(kind, [])}
    for slug in sorted(n.keys() - o.keys()):
        lines.append(f"- New {kind[:-1]}: [{n[slug]['title']}]({n[slug].get('link') or SITE + '/' + slug + '/'})")
    for slug in sorted(n.keys() & o.keys()):
        if n[slug].get("modified") != o[slug].get("modified"):
            lines.append(f"- Updated {kind[:-1]}: [{n[slug]['title']}]({n[slug].get('link') or SITE + '/' + slug + '/'})")
    for slug in sorted(o.keys() - n.keys()):
        lines.append(f"- Removed {kind[:-1]}: {o[slug]['title']}")
if old.get("name") != new.get("name") or old.get("description") != new.get("description"):
    lines.append(f"- Site title/description changed: {new.get('name')} — {new.get('description')}")
today = datetime.date.today().isoformat()
entry = f"## {today}\n\n" + ("\n".join(lines) if lines else "- Snapshot updated.") + "\n\n"
prev = open("CHANGELOG.md").read() if os.path.exists("CHANGELOG.md") else "# Changelog\n\n"
head, _, rest = prev.partition("\n\n")
open("CHANGELOG.md", "w").write(head + "\n\n" + entry + rest)
json.dump(new, open("snapshot.json", "w"), indent=2, ensure_ascii=False, sort_keys=True)
print("snapshot updated")
