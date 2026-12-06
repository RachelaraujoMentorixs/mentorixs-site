#!/usr/bin/env python3
"""Ajustes de SEO aplicados na hora da publicacao do site Mentorixs.

Roda depois que o site e extraido em _site. Faz, para todas as paginas:
canonical, hreflang absoluto (+ x-default), imagens de compartilhamento,
dados estruturados (JSON-LD), sitemap.xml, robots.txt e o redirecionamento
da pagina antiga EHS Corporate. Se existir o arquivo ga4-id.txt, instala o
Google Analytics 4 somente depois do aceite do visitante.
"""
import html as H
import json
import os
import re
import sys
from datetime import date

SITE = sys.argv[1] if len(sys.argv) > 1 else '_site'
BASE = 'https://www.mentorixs.com.br'
TODAY = date.today().isoformat()
GA4 = ''
if os.path.exists('ga4-id.txt'):
    GA4 = open('ga4-id.txt').read().strip()

EHS_PT = '/pt/sistemas/mentorixs-ehs/'
CORPORATE = ['pt/sistemas/mentorixs-ehs-corporate/index.html',
             'en/systems/mentorixs-ehs-corporate/index.html']
EHS_EN = '/en/systems/mentorixs-ehs/'


def clean_url(rel):
    rel = rel.replace(os.sep, '/')
    if rel.endswith('index.html'):
        return '/' + rel[:-len('index.html')]
    return '/' + rel


def read(p):
    return open(p, encoding='utf-8').read()


def write(p, t):
    open(p, 'w', encoding='utf-8').write(t)


def og_image(rel):
    r = rel.replace(os.sep, '/')
    if 'mentorixs-law' in r:
        n = 'og-law'
    elif 'mentorixs-ehs' in r:
        n = 'og-ehs'
    elif 'desenvolvimento-personalizado' in r or 'custom-development' in r:
        n = 'og-solutions'
    else:
        n = 'og-mentorixs'
    return f'{BASE}/assets/img/og/{n}.png'


# ---- 0. material gratuito: pagina da planilha e o arquivo para baixar ----
import shutil
if os.path.exists('planilha.html'):
    d = os.path.join(SITE, 'pt/recursos/planilha-controle-prazos-sst')
    os.makedirs(d, exist_ok=True)
    shutil.copy('planilha.html', os.path.join(d, 'index.html'))
if os.path.exists('controle-de-prazos-sst-mentorixs.xlsx'):
    d = os.path.join(SITE, 'assets/downloads')
    os.makedirs(d, exist_ok=True)
    shutil.copy('controle-de-prazos-sst-mentorixs.xlsx', d)

# ---- 1. pagina antiga EHS Corporate: redireciona para o EHS ----
redirected = set()
for rel in CORPORATE:
    p = os.path.join(SITE, rel)
    if os.path.exists(p):
        dest = BASE + (EHS_EN if rel.startswith('en/') else EHS_PT)
        lang = 'en' if rel.startswith('en/') else 'pt-BR'
        write(p, f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><title>Mentorixs EHS</title>
<meta name="robots" content="noindex,follow"><link rel="canonical" href="{dest}">
<meta http-equiv="refresh" content="0; url={dest}"></head>
<body><p><a href="{dest}">Mentorixs EHS</a></p></body></html>''')
        redirected.add(rel.replace(os.sep, '/'))

# ---- 2. coleta as paginas ----
pages = []
for root, _, files in os.walk(SITE):
    for f in files:
        if f != 'index.html':
            continue
        full = os.path.join(root, f)
        rel = os.path.relpath(full, SITE).replace(os.sep, '/')
        if rel == 'index.html' or rel in redirected:
            continue
        pages.append(rel)
pages.sort()

HEAD_STRIP = [
    r'\s*<link\s+rel="canonical"[^>]*>',
    r'\s*<link\s+rel="alternate"\s+hreflang[^>]*>',
    r'\s*<meta\s+property="og:url"[^>]*>',
    r'\s*<meta\s+property="og:image[^"]*"[^>]*>',
    r'\s*<meta\s+name="twitter:[^"]*"[^>]*>',
]


def parse_alternates(text, rel):
    out = []
    for m in re.finditer(r'<link\s+rel="alternate"\s+hreflang="([^"]+)"\s+href="([^"]+)"', text):
        lang, href = m.group(1), m.group(2)
        if href.startswith('http'):
            u = href
            target = None
        else:
            target = os.path.normpath(os.path.join(os.path.dirname(rel), href)).replace(os.sep, '/')
            if target.startswith('..'):
                continue
            if not os.path.exists(os.path.join(SITE, target)) or target in redirected:
                continue
            u = BASE + clean_url(target)
        out.append((lang, u))
    return out


def meta(text, name, attr='name'):
    m = re.search(rf'<meta\s+{attr}="{name}"\s+content="([^"]*)"', text)
    return H.unescape(m.group(1)) if m else ''


def faq_items(text):
    items = []
    for m in re.finditer(r'<details[^>]*>\s*<summary[^>]*>(.*?)</summary>\s*<p[^>]*>(.*?)</p>', text, flags=re.S):
        q = H.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()
        a = H.unescape(re.sub(r'<[^>]+>', '', m.group(2))).strip()
        if q and a:
            items.append({'@type': 'Question', 'name': q,
                          'acceptedAnswer': {'@type': 'Answer', 'text': a}})
    return items


ORG = {
    '@type': 'Organization', '@id': BASE + '/#organizacao', 'name': 'Mentorixs',
    'url': BASE + '/', 'logo': BASE + '/assets/brand/mentorixs-logo.png',
    'sameAs': ['https://www.instagram.com/mentorixs_/'],
    'description': 'Empresa de tecnologia que desenvolve sistemas e aplicativos sob medida e plataformas prontas por assinatura.'}


def jsonld(rel, text, canonical):
    r = rel.replace(os.sep, '/')
    desc = meta(text, 'description')
    title = re.search(r'<title>(.*?)</title>', text, flags=re.S)
    title = H.unescape(title.group(1)).strip() if title else 'Mentorixs'
    g = []
    if r in ('pt/index.html', 'en/index.html'):
        lang = 'pt-BR' if r.startswith('pt') else 'en-US'
        g = [ORG, {'@type': 'WebSite', '@id': BASE + '/#site', 'name': 'Mentorixs',
                   'url': BASE + '/', 'inLanguage': lang, 'publisher': {'@id': BASE + '/#organizacao'}}]
    elif r in ('pt/sistemas/mentorixs-ehs/index.html', 'en/systems/mentorixs-ehs/index.html'):
        g = [{'@type': 'SoftwareApplication', 'name': 'Mentorixs EHS',
              'applicationCategory': 'BusinessApplication', 'operatingSystem': 'Web',
              'url': canonical, 'description': desc,
              'publisher': {'@id': BASE + '/#organizacao'},
              'offers': {'@type': 'Offer', 'name': 'Mentorixs Free', 'price': '0',
                         'priceCurrency': 'BRL', 'url': 'https://ehs.mentorixs.com.br/cadastro?plano=free'}}, ORG]
        q = faq_items(text)
        if q:
            g.append({'@type': 'FAQPage', 'mainEntity': q})
    elif r in ('pt/desenvolvimento-personalizado/index.html', 'en/custom-development/index.html'):
        g = [{'@type': 'Service', 'name': title, 'url': canonical, 'description': desc,
              'serviceType': 'Desenvolvimento de software sob medida', 'areaServed': 'BR',
              'provider': {'@id': BASE + '/#organizacao'}}, ORG]
    elif r.startswith('pt/blog/') and r != 'pt/blog/index.html':
        g = [{'@type': 'BlogPosting', 'headline': title.split(' | ')[0], 'description': desc,
              'mainEntityOfPage': canonical, 'inLanguage': 'pt-BR', 'dateModified': TODAY,
              'author': {'@id': BASE + '/#organizacao'}, 'publisher': {'@id': BASE + '/#organizacao'}}, ORG]
    else:
        g = [{'@type': 'WebPage', 'name': title, 'url': canonical, 'description': desc,
              'isPartOf': {'@id': BASE + '/#site'}, 'publisher': {'@id': BASE + '/#organizacao'}}]
    return '<script type="application/ld+json">' + json.dumps(
        {'@context': 'https://schema.org', '@graph': g}, ensure_ascii=False).replace('</', '<\\/') + '</script>'


GA_SNIPPET = '''<style>#mx-ck{position:fixed;left:16px;right:16px;bottom:16px;z-index:9999;max-width:560px;margin-inline:auto;background:#1f1440;color:#fff;border-radius:14px;padding:16px 18px;font:15px/1.45 system-ui,sans-serif;box-shadow:0 18px 40px -16px rgba(0,0,0,.6)}#mx-ck p{margin:0 0 12px}#mx-ck a{color:#8fd3e8}#mx-ck button{font:inherit;font-weight:700;border-radius:10px;padding:9px 16px;margin-right:8px;cursor:pointer;border:1px solid #8fd3e8;background:transparent;color:#fff}#mx-ck button.ok{background:#5bb2cd;color:#1d1a33;border-color:#5bb2cd}</style>
<script>(function(){var ID="%s",PT=document.documentElement.lang.indexOf('pt')===0,k='mx-consent',s=null;
try{s=localStorage.getItem(k)}catch(e){}
window.dataLayer=window.dataLayer||[];function g(){dataLayer.push(arguments)}window.gtag=g;
g('consent','default',{analytics_storage:'denied',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
function load(){if(window.__mxga)return;window.__mxga=1;var t=document.createElement('script');t.async=1;t.src='https://www.googletagmanager.com/gtag/js?id='+ID;document.head.appendChild(t);g('js',new Date());g('config',ID,{anonymize_ip:true});}
function grant(){g('consent','update',{analytics_storage:'granted'});load();}
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');if(!a||!window.__mxga)return;var h=a.getAttribute('href')||'',n=null;
if(h.indexOf('wa.me')>-1)n='clique_whatsapp';else if(h.indexOf('cadastro?plano=free')>-1)n='clique_criar_conta_gratis';else if(h.indexOf('cadastro?plano=teste')>-1)n='clique_teste_7_dias';else if(h.indexOf('briefing')>-1||h.indexOf('desenvolvimento-personalizado')>-1)n='clique_briefing';else if(h.indexOf('/assets/downloads/')>-1)n='download_planilha_sst';
if(n)g('event',n,{link_url:h});});
if(s==='granted'){grant();return}if(s==='denied'){return}
function bar(){var d=document.createElement('div');d.id='mx-ck';d.setAttribute('role','dialog');d.setAttribute('aria-label','Cookies');
d.innerHTML='<p>'+(PT?'Usamos cookies de medição (Google Analytics) para entender como o site é usado e melhorá-lo. Você pode recusar. Veja a <a href="/pt/contato/index.html">política de privacidade</a>.':'We use measurement cookies (Google Analytics) to understand how the site is used. You can decline.')+'</p><button class="ok" type="button">'+(PT?'Aceitar':'Accept')+'</button><button type="button">'+(PT?'Recusar':'Decline')+'</button>';
d.querySelector('.ok').onclick=function(){try{localStorage.setItem(k,'granted')}catch(e){}grant();d.remove()};
d.querySelectorAll('button')[1].onclick=function(){try{localStorage.setItem(k,'denied')}catch(e){}d.remove()};
document.body.appendChild(d)}
if(document.body)bar();else document.addEventListener('DOMContentLoaded',bar);})();</script>'''

OVERRIDES = {
 'pt/index.html': ('Sistemas sob medida para empresas | Mentorixs',
   'Desenvolvemos sistemas e aplicativos sob medida a partir dos processos da sua empresa. Ou assine um sistema pronto, como o Mentorixs EHS.'),
 'pt/sistemas/mentorixs-ehs/index.html': ('Sistema de gestão de SST para consultorias e clínicas',
   'Controle prazos, clientes e ordens de serviço de SST em um só lugar. Comece grátis com EHS Check e Prazos.'),
 'pt/desenvolvimento-personalizado/index.html': ('Desenvolvimento de sistemas e aplicativos sob medida',
   'Sistemas de gestão, portais, CRM, automações e integrações feitos para a sua operação. Conte o que você precisa.'),
}


def apply_override(text, rel):
    if rel not in OVERRIDES:
        return text
    t, d = OVERRIDES[rel]
    te, de = H.escape(t, quote=True), H.escape(d, quote=True)
    text = re.sub(r'<title>.*?</title>', lambda m: '<title>' + te + '</title>', text, count=1, flags=re.S)
    for pat, v in ((r'(<meta\s+name="description"\s+content=")[^"]*(")', de),
                   (r'(<meta\s+property="og:description"\s+content=")[^"]*(")', de),
                   (r'(<meta\s+property="og:title"\s+content=")[^"]*(")', te)):
        text = re.sub(pat, lambda m, v=v: m.group(1) + v + m.group(2), text, count=1)
    return text


BLOG_LI = '<li><a href="/pt/blog/">Blog</a></li><li><a href="/pt/recursos/planilha-controle-prazos-sst/">Planilha grátis de SST</a></li>'
FOOT_RE = re.compile(r'(<li><a href="[^"]*pt/sobre/index\.html">Sobre a Mentorixs</a></li>)')

sitemap_entries = []
for rel in pages:
    full = os.path.join(SITE, rel)
    text = read(full)
    text = apply_override(text, rel)
    if rel.startswith('pt/') and '/pt/blog/' not in text.split('<footer',1)[-1]:
        text = FOOT_RE.sub(lambda m: m.group(1) + BLOG_LI, text, count=1)
    canonical = BASE + clean_url(rel)
    alts = parse_alternates(text, rel)
    for pat in HEAD_STRIP:
        text = re.sub(pat, '', text)
    block = [f'<link rel="canonical" href="{canonical}">']
    langs = {l for l, _ in alts}
    if alts:
        selfseen = any(u == canonical for _, u in alts)
        for lang, u in alts:
            block.append(f'<link rel="alternate" hreflang="{lang}" href="{u}">')
        if not selfseen:
            block.append(f'<link rel="alternate" hreflang="{"pt-BR" if rel.startswith("pt/") else "en-US"}" href="{canonical}">')
        pt = next((u for l, u in alts if l.lower().startswith('pt')), canonical if rel.startswith('pt/') else None)
        if pt:
            block.append(f'<link rel="alternate" hreflang="x-default" href="{pt}">')
    title = re.search(r'<title>(.*?)</title>', text, flags=re.S)
    title = H.unescape(title.group(1)).strip() if title else 'Mentorixs'
    img = og_image(rel)
    block += [
        f'<meta property="og:url" content="{canonical}">',
        f'<meta property="og:image" content="{img}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{H.escape(title, quote=True)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:image" content="{img}">',
    ]
    if 'application/ld+json' not in text:
        block.append(jsonld(rel, text, canonical))
    robots = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', text)
    text = text.replace('</head>', '\n  ' + '\n  '.join(block) + '\n</head>', 1)
    if GA4 and 'mx-ck' not in text:
        text = text.replace('</body>', GA_SNIPPET % GA4 + '\n</body>', 1)
    write(full, text)
    if not (robots and 'noindex' in robots.group(1)):
        sitemap_entries.append((canonical, alts))

# ---- 3. sitemap.xml e robots.txt ----
lines = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
for url, alts in sitemap_entries:
    lines.append('  <url>')
    lines.append(f'    <loc>{url}</loc>')
    lines.append(f'    <lastmod>{TODAY}</lastmod>')
    for lang, u in alts:
        lines.append(f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{u}"/>')
    lines.append('  </url>')
lines.append('</urlset>')
write(os.path.join(SITE, 'sitemap.xml'), '\n'.join(lines) + '\n')
write(os.path.join(SITE, 'robots.txt'),
      'User-agent: *\nAllow: /\n\nSitemap: ' + BASE + '/sitemap.xml\n')
print(f'SEO: {len(pages)} paginas ajustadas, {len(sitemap_entries)} no sitemap, GA4={"sim" if GA4 else "nao"}')
