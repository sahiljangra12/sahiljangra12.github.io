"""Build standalone pages using project descriptions and URLs from the portfolio."""
import html
import json
import re
from pathlib import Path
from string import Template

HERE = Path(__file__).parent
TOPICS = {
    'Climate': 'elnino grid trees heat climate energy',
    'Health': 'air flu medbio claimback',
    'Development': 'thesis sdg krishi rootline',
    'Methods': 'asda neural replicaudit email policyaudit aisearch academic',
    'Open tools': 'billback basket charm bluejay opendata studio',
}
FEATURES = {
    'trees': ('Causal inference', 'I compared nearby blocks over time and estimated a 0.026 °C drop in summer surface temperature per young tree. The study measures surface heat, not air temperature.'),
    'krishi': ('Satellite agriculture', 'Farmers can check satellite observations, compare crop budgets and look up market prices in Hindi or English.'),
    'replicaudit': ('Research integrity', 'Can a published result be reproduced? ReplicAudit reruns analysis code and flags estimates for human review.'),
    'thesis': ('Undergraduate thesis', 'I compared living conditions and environmental pressure across three periods from 1990 to 2023. The associations weakened over time.'),
    'heat': ('Environmental health', 'Explore where high surface temperatures coincide with limited resources across Baltimore neighborhoods.'),
    'flu': ('Forecasting', 'Three models forecast weekly flu hospital admissions across the United States, up to four weeks ahead.'),
}
LAB = {
    'krishi': 'Select a field in Haryana and inspect its satellite report.',
    'neural': 'Change the network architecture and watch training unfold.',
    'asda': 'Experiment with sampling and regression in 13 statistics labs.',
    'email': 'Compare treatment and control groups in a randomized email experiment.',
    'replicaudit': 'Inspect a replication audit or submit a paper with its code.',
    'heat': 'Compare heat exposure and social vulnerability across Baltimore.',
    'sdg': 'Compare progress across India’s 17 sustainable development goals.',
    'elnino': 'Follow ocean temperature changes across the equatorial Pacific.',
    'flu': 'Compare state forecasts with reported hospital admissions.',
}
ESC = html.escape


def build(out, soup, paths, site):
    template = Template((HERE / 'front.html').read_text(encoding='utf-8'))
    records = {}
    for tag in soup.select('.study-tag[id]'):
        key = tag['id'][2:]
        block = tag.find_next_sibling()
        name = re.sub(r'^New +', '', tag.get_text(' ', strip=True))
        topic = next((t for t, ids in TOPICS.items() if key in ids.split()), 'Other')
        summary = block.p.get_text(' ', strip=True)
        art = soup.select_one(f'.poster-index [href="#s-{key}"] img')
        records[key] = dict(name=name, topic=topic, url=paths[tag['id']], text=summary,
                            image=art['src'] if art else '', launch=block.select_one('a[href]')['href'])
    cv = soup.select_one('a[download="CV_Sahil.pdf"]')['href']

    def card(key, lab=False):
        p = records[key]
        category, desc = FEATURES.get(key, (p['topic'], p['text']))
        url = p['launch'] if lab else p['url']
        if lab:
            desc = LAB[key]
        picture = f'<img width="800" height="450" loading="lazy" alt="" src="{ESC(p["image"])}">' if p['image'] else ''
        return f"""<article><a href="{ESC(url)}">{picture}<div><small>{ESC(category)}</small>
        <h3>{ESC(p['name'])} <span>↗︎</span></h3><p>{ESC(desc)}</p></div></a></article>"""

    def row(key):
        p = records[key]
        keywords = FEATURES.get(key, ('', ''))[0] + ' ' + p['text']
        return f"""<a class="row" href="{p['url']}" data-topic="{p['topic']}" data-description="{ESC(keywords)}">
        <small>{p['topic']}</small><strong>{ESC(p['name'])}</strong><span>↗︎</span></a>"""

    filters = ''.join(f'<option>{t}</option>' for t in sorted({p['topic'] for p in records.values()}))
    papers = ''
    for key, kind in [('trees','Working paper'), ('heat','Working paper'), ('climate','Working paper'), ('thesis','TISS thesis')]:
        p = records[key]
        pdf = soup.find(id='s-'+key).find_next_sibling().select_one('a[href$=".pdf"]')['href']
        bib = '@misc{sahil2026'+key+',\n  author = {Sahil},\n  title = {' + p['name'].replace('&',r'\&') + '},\n  note = {' + kind + '},\n  url = {' + site + p['url'] + '}\n}'
        papers += f"""<details><summary>{ESC(p['name'])} <small>{kind}</small></summary>
        <a href="{p['url']}">Study →</a> · <a href="{ESC(pdf)}">Paper PDF ↗︎</a>
        <pre>{ESC(bib)}</pre><button class="copy">Copy BibTeX</button></details>"""
    data = [dict(name='About Sahil',url='/about/',text='I’m an MSE Data Science student at Johns Hopkins University and a research assistant with Prof. Paul J. Ferraro. I studied analytics and sustainability at TISS Mumbai. My research covers climate, cities and development.'),
            dict(name='Contact and collaboration',url='/contact/',text='Find my email, LinkedIn and GitHub on the contact page.')]
    for key,p in records.items():
        data.append(dict(name=p['name'],url=p['url'],text=p['text'],tags=p['topic']+' '+FEATURES.get(key, ('',''))[0]))
    root = HERE.parent / 'docs' / 'assets'
    (root/'directory.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    original = out.copy()
    if len(records) != len([k for k in paths if k.startswith('s-')]):
        raise ValueError('Project routes and archive entries differ')
    for mode, url, title, desc in [
        ('home','/','Sahil — Data Science & Research','Climate, cities and development research by Sahil, a Johns Hopkins data science graduate student.'),
        ('archive','/research/','Research archive · Sahil','Search studies, working papers, coursework and open tools by research area.'),
        ('lab','/lab/','Sahil Lab','Explore interactive experiments, satellite data, forecasting and research tools.')]:
        # Keep the previous metadata, including structured data and social previews.
        source = original.get(url,original['/'])
        head = source.split('<link rel="preload"')[0]
        if mode=='lab':
            head = head.replace(site+'/"', site+'/lab/"').replace('Sahil — Data Science &amp; Research',title)
            head = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?description" content=")[^"]*',r'\g<1>'+desc,head)
        head = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?title" content=")[^"]*',r'\g<1>'+ESC(title),head)
        head = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?description" content=")[^"]*',r'\g<1>'+ESC(desc),head)
        head = re.sub('<title>.*?</title>', '<title>'+ESC(title)+'</title>', head)
        if mode=='home':
            head += ''.join(re.findall(r'<script type="application/ld\+json">.*?</script>',source))
        out[url] = template.substitute(head=head,mode=mode,cv=cv,filters=filters,
            cards=''.join(card(k) for k in FEATURES) if mode=='home' else '',
            labs=''.join(card(k,True) for k in LAB) if mode=='lab' else '',
            rows=''.join(row(k) for k in records) if mode=='archive' else '',
            papers=papers if mode=='archive' else '', count=len(records),
            paths=json.dumps(paths), view=title)

        for section in ('home', 'lab', 'archive'):
            if section != mode:
                start = out[url].index(f'<section class="only-{section}">')
                end = out[url].index('<!-- end '+section+' -->', start)
                out[url] = out[url][:start] + out[url][end:]
