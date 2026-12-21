#!/usr/bin/env python3
"""
Refait les listes de chaînes gratuites, une par pays (countries/xx.m3u) : plusieurs annuaires publics sous licence
libre mélangés, sans doublons, sans chaînes payantes connues ni serveurs pirates repérés.

    python3 construire.py [dossier de sortie] [pays…]

Lancé chaque nuit par GitHub (.github/workflows/listes.yml). Aucune vidéo ici : seulement des adresses publiques.
"""
import collections, concurrent.futures as cf, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ORG = "https://iptv-org.github.io"
# Annuaires d'un seul pays, limités aux flux publics et officiels : (adresse, groupes gardés ou None, groupes écartés).
EXTRA = {
    "es": ("https://www.tdtchannels.com/lists/tv.m3u8", None, r"^(Int\.|Eventuales|Deportivos Int)"),
    "pt": ("https://raw.githubusercontent.com/LITUATUI/M3UPT/main/M3U/M3UPT.m3u", r"^TV$", None),
}
# Listes par langue (téléphone dont le pays n'est pas connu), avec les règles de leur pays principal.
LANGS = {"eng": "us", "fra": "fr", "spa": "es", "deu": "de", "ita": "it", "nld": "nl", "por": "br", "ara": "eg", "ces": "cz",
         "hin": "in", "ind": "id", "jpn": "jp", "kor": "kr", "pol": "pl", "ron": "ro", "rus": "ru", "swe": "se", "tha": "th",
         "tur": "tr", "ukr": "ua", "vie": "vn", "zho": "cn"}
HERE = os.path.dirname(os.path.abspath(__file__))
# Services gratuits payés par la pub : leurs chaînes sont gratuites, même celles qui portent un nom de chaîne payante.
FAST_HOST = re.compile(r"(^|\.)(pluto\.tv|plex\.tv|plex\.wurl\.com|wurl\.(com|tv)|amagi\.tv|samsung\.[a-z.]+|jmp2\.uk|rakuten\.tv|roku\.com|"
                       r"xumo\.com|tubi\.(tv|video|io)|sofast\.tv|frequency\.stream|ottera\.tv|cdn\.klowdtv\.net|tvpass\.org)$")
FAST_NET = re.compile(r"(?i)pluto|samsung tv plus|plex|roku|xumo|tubi|rakuten|filmrise|stirr")
# Hébergeurs partagés par tout le monde : jamais mis de côté en bloc.
SHARED = re.compile(r"(^|\.)(githubusercontent\.com|github\.io|cloudfront\.net|akamaized\.net|akamaihd\.net|googleapis\.com|dailymotion\.com|youtube\.com)$")
IP = re.compile(r"^\d+(\.\d+){3}$|^\[")
# Adresse d'abonné (« /live/nom/motdepasse/123.ts », « ?username= ») : l'abonnement de quelqu'un, revendu ou volé.
ACCOUNT = re.compile(r"^/(live/|movie/)?[^/]+/[^/]+/\d+(\.(ts|m3u8))?$|/get\.php|/live\.php|/play/live|[?&](username|password|mac)=", re.I)


def get(url, tries=3):
    for n in range(tries):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "tivicast-chaines"})
            return urllib.request.urlopen(r, timeout=60).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if n == tries - 1: raise
        except OSError:
            if n == tries - 1: raise
        time.sleep(3 * (n + 1))


def fold(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()
    s = re.sub(r"\s*[\[(][^\])]*[\])]", "", s)                     # « (1080p) », « [Geo-blocked] »
    return re.sub(r"\s+(hd|fhd|uhd|sd|4k)$", "", re.sub(r"\s+", " ", s).strip())


def rules(name):
    out = []
    for l in open(os.path.join(HERE, name), encoding="utf-8"):
        l = l.strip()
        if not l or l.startswith("#"): continue
        m = re.match(r"^\(?([a-z]{2}(?:\|[a-z]{2})*)\)?: (.+)$", l)
        out.append((set(m[1].split("|")) if m else None, re.compile(m[2] if m else l)))
    return out


PAY, FREE, BANNED = rules("payantes.txt"), rules("gratuites.txt"), rules("interdites.txt")
def match(rs, cc, name):
    cc = LANGS.get(cc, cc)
    return any((c is None or cc in c) and r.search(name) for c, r in rs)


class Entry:
    def __init__(self, info, opts, url):
        self.info, self.opts, self.url = info, opts, url
        self.name = info.rsplit(",", 1)[-1].strip()
        self.key = fold(self.name)
        m = re.search(r'tvg-id="([^"@]*)', info)
        self.id = m[1] if m else ""
        m = re.search(r'group-title="([^"]*)"', info)
        self.group = m[1] if m else ""
        u = urllib.parse.urlsplit(url)
        self.host = (u.hostname or "").lower()
        self.account = bool(ACCOUNT.search(u.path + ("?" + u.query if u.query else "")))
    def lines(self): return [self.info, *self.opts, self.url]


def parse(text):
    out, info, opts = [], None, []
    for l in (text or "").splitlines():
        l = l.strip()
        if l.startswith("#EXTINF"): info, opts = l, []
        elif l.startswith("#EXTVLCOPT") or l.startswith("#KODIPROP"): opts.append(l)
        elif l and not l.startswith("#") and info:
            if l.startswith("http"):
                try: out.append(Entry(info, opts, l))
                except ValueError: pass          # adresse mal formée
            info, opts = None, []
    return out


def guides(text):
    """Adresses des guides des programmes, écrites en tête de la liste."""
    m = re.search(r'(?:x-tvg-url|url-tvg)="([^"]+)"', (text or "").split("\n", 1)[0])
    return [u.strip() for u in m[1].split(",") if u.strip()] if m else []


def main():
    dest = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "site")
    only = {c.lower() for c in sys.argv[2:]}
    channels = {c["id"]: c for c in json.loads(get(f"{ORG}/api/channels.json"))}
    codes = [{"GB": "UK"}.get(c["code"], c["code"]).lower() for c in json.loads(get(f"{ORG}/api/countries.json"))]
    codes = [c for c in codes if not only or c in only]

    files = {cc: f"countries/{cc}" for cc in codes}
    if not only: files |= {g: f"languages/{g}" for g in LANGS}
    epg = {}

    def load(cc):
        text = get(f"{ORG}/iptv/{files[cc]}.m3u")
        l, epg[cc] = parse(text), guides(text)
        if cc in EXTRA:
            url, keep, drop = EXTRA[cc]
            try: text = get(url); more = parse(text); epg[cc] = guides(text) + epg[cc]
            except OSError as e: print(f"{cc} : {url} injoignable ({e})", file=sys.stderr); more = []
            # L'annuaire national d'abord : mieux tenu, dans l'ordre des chaînes.
            l = [e for e in more if (not keep or re.search(keep, e.group)) and not (drop and re.search(drop, e.group))] + l
        return l
    with cf.ThreadPoolExecutor(8) as ex: lists = dict(zip(files, ex.map(load, files)))

    def fast(e):
        return bool(FAST_HOST.search(e.host) or FAST_NET.search((channels.get(e.id) or {}).get("network") or ""))
    def pay(cc, e): return not fast(e) and not match(FREE, cc, e.key) and match(PAY, cc, e.key)

    # Serveur pirate : une adresse sans nom, un abonnement, ou au moins deux chaînes payantes différentes. Jugé sur
    # tous les pays à la fois ; les chaînes gratuites connues y restent (certains hébergeurs servent les deux).
    paid = collections.defaultdict(set)
    for cc, l in lists.items():
        for e in l:
            if pay(cc, e): paid[e.host].add(e.key)
    pirate = {h for h, names in paid.items() if len(names) >= 2 and not SHARED.search(h)}

    for d in ("countries", "languages"): os.makedirs(os.path.join(dest, d), exist_ok=True)
    report, total = {}, 0
    for cc, l in lists.items():
        kept, seen, why = [], set(), collections.Counter()
        for e in l:
            c = channels.get(e.id) or {}
            u = e.url.split("?")[0].replace("https://", "http://")
            if u in seen and "?" not in e.url: why["double"] += 1; continue
            if e.url in seen: why["double"] += 1; continue
            if c.get("is_nsfw") or "xxx" in (c.get("categories") or []): why["adulte"] += 1; continue
            if match(BANNED, cc, e.key): why["interdite"] += 1; continue
            if pay(cc, e): why["payante"] += 1; continue
            if IP.match(e.host) or e.account: why["serveur"] += 1; continue
            if e.host in pirate and not match(FREE, cc, e.key): why["serveur"] += 1; continue
            seen |= {u, e.url}; kept.append(e)
        if not kept: continue
        with open(os.path.join(dest, files[cc] + ".m3u"), "w", encoding="utf-8") as f:
            f.write("#EXTM3U" + (f' x-tvg-url="{",".join(dict.fromkeys(epg[cc]))}"' if epg.get(cc) else "") + "\n" + "\n".join("\n".join(e.lines()) for e in kept) + "\n")
        report[cc] = {"avant": len(l), "apres": len(kept), **why}
        if cc not in LANGS: total += len(kept)
    json.dump({"date": time.strftime("%Y-%m-%d"), "chaines": total, "pays": report}, open(os.path.join(dest, "rapport.json"), "w"), indent=1)
    print(f"{sum(c not in LANGS for c in report)} pays, {total} chaînes ; serveurs écartés : {len(pirate)}")
    # Une source en panne ne doit pas vider les listes : on refuse de publier un résultat trop maigre.
    if not only and (len(report) < 170 or total < 5000): sys.exit("résultat trop maigre : rien n'est publié")
    return lists, pay, pirate


if __name__ == "__main__": main()
