"""Public evidence for development briefs. All topic matching happens locally."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html import unescape
import json
import re
import time
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import Request, build_opener

import competitor_audit
import page_inventory


# Only the fixed public search phrases can leave the project.
TOPICS = (
    (r'пожар|огнетуш|огнезащит|возгоран|тушени', 'fire suppression'),
    (r'порошков|аэрозол|газов', 'fire extinguishing agents'),
    (r'сигнализац|датчик|извещател', 'fire detection systems'),
    (r'электро|аккумулятор|батаре', 'battery fire suppression'),
    (r'проектирован|монтаж|обслуживан', 'fire protection systems'),
    (r'самосвал|спецтехник|белаз|карьерн|горнодобыв|экскаватор', 'mining vehicle fire suppression'),
)
CATALOGUES = (
    ('Системы безопасности', 'https://www.secuteck.ru/ssmag-fire', '/articles/'),
    ('Fireman.club', 'https://fireman.club/statyi-polzovateley/', '/statyi-polzovateley/'),
)
STOPS = ('систем','техник','оборудован','использ','проект','одн','новост','работ','предлож','публикац','стать')


def terms(text):
    return {word[:6] for word in re.findall(r'[а-яё]{4,}', text.casefold())
            if not word.startswith(STOPS)}


@lru_cache(maxsize=12)
def catalogue(name, url, prefix, period):
    host = urlsplit(url).hostname
    _, page = competitor_audit.page(url, {host})
    articles = {}
    for href, title in page.links:
        link = urlsplit(urljoin(url, href))
        if (link.scheme != 'https' or link.netloc != host or not link.path.startswith(prefix)
                or link.path == prefix or '/page/' in link.path or len(title)<20):
            continue
        articles[link._replace(query='', fragment='').geturl()] = (name, title)
    return articles


def article_examples(text, period):
    keywords = terms(text)
    candidates = []
    for name, url, prefix in CATALOGUES:
        try:
            pages = catalogue(name, url, prefix, period)
        except (OSError, ValueError, UnicodeError):
            continue
        for link, (_, title) in pages.items():
            overlap = keywords & terms(title)
            if overlap:
                candidates.append((len(overlap), name, title, link))
    candidates.sort(key=lambda row: -row[0])
    selected = candidates[:3]
    results = []
    for (_, name, title, link), page in zip(selected, page_inventory.inspect_pages([r[3] for r in selected])):
        if page['состояние']!='HTML прочитан' or not page.get('фрагменты текста'):
            continue
        excerpts = sorted(page['фрагменты текста'],key=lambda t:-len(terms(t)&keywords))
        results.append({'title':title, 'publisher':name, 'url':link,
                        'checked':page['дата'][:10], 'excerpt':' '.join(excerpts[:2])})
    return results


@lru_cache(maxsize=16)
def papers(topic, period):
    host = 'api.crossref.org'
    url = 'https://'+host+'/works?query.title='+quote(topic)+'&filter=has-abstract:true&rows=8'
    request = Request(url, headers={'User-Agent':'VectorResearch/1.0','Accept':'application/json'})
    with build_opener(competitor_audit.Redirects({host})).open(request,timeout=8) as response:
        raw = response.read(1500001)
        if len(raw)>1500000:
            raise ValueError('Ответ Crossref слишком большой.')
        items = json.loads(raw)['message']['items']
    publications = []
    for item in items:
        title = next(iter(item.get('title') or []),'')
        doi = item.get('DOI','')
        abstract = unescape(re.sub(r'<[^>]+>',' ',item.get('abstract') or ''))
        if not title or not abstract or not re.fullmatch(r'10\.\d{4,9}/[^\s]+',doi):
            continue
        if not set(topic.split()) & set(re.findall(r'[a-z]+',title.casefold())):
            continue
        dates = item.get('published',{}).get('date-parts') or [[]]
        publications.append({'title':unescape(title)[:280], 'publisher':unescape(next(iter(item.get('container-title') or []),'Crossref'))[:180],
            'year':dates[0][0] if dates[0] else None, 'url':'https://doi.org/'+quote(doi,safe='/'),
            'excerpt':' '.join(abstract.split())[:850]})
        if len(publications)==2:
            break
    return publications


def find(brief, phrases):
    text = ' '.join([brief.get('topic',''),brief.get('task',''),brief.get('description',''),*phrases]).casefold()
    matches = [topic for pattern,topic in TOPICS if re.search(pattern,text)]
    if not matches:
        return []
    period = int(time.time()//21600)
    with ThreadPoolExecutor(max_workers=2) as pool:
        articles = pool.submit(article_examples,text,period)
        research = pool.submit(papers,matches[-1],period)
        results = articles.result()
        try:
            results.extend(research.result())
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            pass
    return results
