"""Novità ufficiali di Cose di Claude: legge le pagine pubbliche di Anthropic e scrive ufficiali.json.

Gira ogni ora su GitHub (gratis, senza AI). Fonti:
  - claude.com/changelog         le novità dei prodotti (titoli in inglese, come li scrive Anthropic)
  - anthropic.com/news           gli annunci e le ricerche
  - registro npm di Claude Code  la versione nuova, con il registro delle modifiche
Ogni riga: [giorno, titolo, fonte, indirizzo]. Una fonte che non risponde non ferma le altre.
"""
import datetime, html, json, os, re, sys, urllib.request

QUI = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.normpath(os.path.join(QUI, '..', '..', 'ufficiali.json'))
UA = {'User-Agent': 'Mozilla/5.0 (compatible; CoseDiClaude/1.0)'}
OGGI = datetime.date.today()
TIENI_GIORNI, TIENI_MAX = 60, 40


def leggi(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def giorno(t):
    return datetime.datetime.strptime(re.sub(r'\s+', ' ', t.strip()), '%b %d, %Y').date().isoformat()


def pulito(t):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t))).strip()


def changelog():
    s, out = leggi('https://claude.com/changelog'), []
    for a in re.findall(r'<article[^>]*>(.*?)</article>', s, re.S):
        d = re.search(r'postDate[^>]*>(.*?)</span>', a)
        h = re.search(r'<h2[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', a, re.S)
        if d and h:
            out.append([giorno(d.group(1)), pulito(h.group(2)), 'changelog', 'https://claude.com' + h.group(1) if h.group(1).startswith('/') else h.group(1)])
    return out


def notizie():
    s, out, visti = leggi('https://www.anthropic.com/news'), [], set()
    for m in re.finditer(r'<time[^>]*>(.*?)</time>', s):
        h = re.search(r'href="(/[^"]+)"[^>]*>\s*<(h\d|span)[^>]*>(.*?)</\2>', s[m.end():m.end() + 1500], re.S)
        if not h or h.group(1) in visti or h.group(1).startswith('/news/announcements'):
            continue
        visti.add(h.group(1))
        out.append([giorno(m.group(1)), pulito(h.group(3)), 'Anthropic', 'https://www.anthropic.com' + h.group(1)])
    return out


def claude_code(vecchie):
    v = json.loads(leggi('https://registry.npmjs.org/@anthropic-ai/claude-code/latest'))['version']
    tit = 'Claude Code arriva alla versione ' + v
    for r in vecchie:
        if r[1] == tit:
            return [r]          # già vista: tiene il giorno in cui è comparsa
    return [[OGGI.isoformat(), tit, 'registro delle versioni', 'https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md']]


def main():
    try:
        vecchie = json.load(open(FILE, encoding='utf-8'))['righe']
    except Exception:
        vecchie = []
    nuove, errori = [], []
    for nome, f in (('changelog', changelog), ('notizie', notizie), ('claude code', lambda: claude_code(vecchie))):
        try:
            r = f()
            if not r:
                raise ValueError('nessuna riga trovata')
            nuove += r
        except Exception as e:
            errori.append(nome + ': ' + str(e)[:200])
    # le versioni di Claude Code: resta solo l'ultima
    if any(r[1].startswith('Claude Code arriva alla versione') for r in nuove):
        vecchie = [r for r in vecchie if not r[1].startswith('Claude Code arriva alla versione')]
    per_url = {}
    for r in vecchie + nuove:          # le nuove vincono sulle vecchie
        per_url[r[3]] = r
    limite = (OGGI - datetime.timedelta(days=TIENI_GIORNI)).isoformat()
    righe = sorted((r for r in per_url.values() if r[0] >= limite), key=lambda r: (r[0], r[1]), reverse=True)[:TIENI_MAX]
    nuovo_testo = '{"righe":[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False) for r in righe) + '\n]}\n'
    try:
        vecchio_testo = open(FILE, encoding='utf-8').read()
    except Exception:
        vecchio_testo = ''
    if nuovo_testo != vecchio_testo:
        open(FILE, 'w', encoding='utf-8').write(nuovo_testo)
        print('scritte', len(righe), 'righe')
    for e in errori:
        print('ATTENZIONE', e, file=sys.stderr)
    if len(errori) == 3:
        sys.exit(1)


if __name__ == '__main__':
    main()
