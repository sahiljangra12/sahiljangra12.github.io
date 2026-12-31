#!/usr/bin/env python3
"""Build the El Niño 2026 project site into docs/elnino-2026/.

Run: python3 tools/elnino/build_site.py
Pages are plain HTML. Every live number and chart is filled in the browser by
assets/site.js from data/enso.json, which update_data.py refreshes each day.
"""
import os, html

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'elnino-2026')
R = '/elnino-2026/'
SITE = 'https://sahiljangra12.github.io' + R
V = '17'   # bump to refresh cached css/js

NAV = [('', 'Overview', 'home'), ('where/', 'Where you live', 'where'), ('myths/', 'Myths', 'myths'), ('numbers/', 'Two numbers', 'numbers'),
       ('food/', 'Food and farming', 'food'), ('tracker/', 'Live tracker', 'tracker'), ('analysis/', 'Our analysis', 'analysis'), ('sources/', 'Sources', 'sources')]

S = {  # sources used across pages
    'cpc': ('NOAA Climate Prediction Center, ENSO Diagnostic Discussion', 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml'),
    'wmo': ('WMO press release, December 2026', 'https://wmo.int/media/press-release/record-breaking-el-nino-set-continue-until-least-march-2027'),
    'wmo_sep': ('WMO El Niño/La Niña Update, September 2026', 'https://wmo.int/news/media-centre/el-nino-set-become-very-strong-raising-risks-of-extreme-weather-2027'),
    'wmo_state': ('WMO State of the Climate 2026 Update', 'https://wmo.int/news/media-centre/state-of-climate-2026-gives-new-meaning-phrase-charts'),
    'nws': ('NOAA / National Weather Service, Winter 2026–27 Outlook', 'https://www.weather.gov/arx/winter2627outlook'),
    'yale': ('Yale Climate Connections, April 2026', 'https://yaleclimateconnections.org/2026/04/a-powerhouse-el-nino-event-appears-to-be-brewing-for-2026-27/'),
    'swell': ('Swellnet, October 2026', 'https://www.swellnet.com/news/swellnet-analysis/2026/10/06/el-nino-flips-trade-winds-their-head'),
    'swe': ('Severe Weather Europe, November 2026 (ERA5 wind ranking)', 'https://www.severe-weather.eu/long-range-2/super-el-nino-2026-2027-breaking-records-pacific-anomaly-seasonal-impact-winter-forecast-explorer-united-states-canada-europe-fa/'),
    'iir': ('Industrial Info Resources, winter energy outlook', 'https://www.industrialinfo.com/news/article/powerful-el-nio-shapes-north-american-winter-energy-outlook--365377'),
    'iizumi': ('Iizumi et al. (2014), Nature Communications 5:3712', 'https://www.doi.org/10.1038/ncomms4712'),
    'wmo_apr': ('WMO news, 24 April 2026', 'https://wmo.int/media/news/wmo-likelihood-increases-of-el-nino'),
    'snow': ('SnowBrains report on the 10 December 2026 NOAA update', 'https://snowbrains.com/noaa-el-nino-update-december-2026/'),
}
def a(k, text=None): return f'<a href="{S[k][1]}" rel="noopener">{text or S[k][0]}</a>'

def page(slug, key, title, desc, body, math=False):
    here = next(t for s_, t, k in NAV if k == key)
    ICON = {'home': '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>', 'where': '<path d="M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>', 'tracker': '<path d="M3 17l5-6 4 3 4-8 5 9"/><path d="M3 21h18"/>', 'analysis': '<path d="M5 20V10M12 20V4M19 20v-7"/>'}
    TAB = [('', 'Home', 'home'), ('where/', 'Regions', 'where'), ('tracker/', 'Tracker', 'tracker'), ('analysis/', 'Analysis', 'analysis')]
    tabs = ''.join(f'<a href="{R}{s_}"{" aria-current=page" if k == key else ""}><svg viewBox="0 0 24 24" aria-hidden="true">{ICON[k]}</svg>{t}</a>' for s_, t, k in TAB)
    sheet = ''.join(f'<a href="{R}{s_}"{" aria-current=page" if k == key else ""}>{t}<span>→</span></a>' for s_, t, k in NAV)
    idx = [k for _, _, k in NAV].index(key); prv = NAV[idx - 1] if idx > 0 else None; nxt = NAV[idx + 1] if idx < len(NAV) - 1 else None
    pager = '<section class="band tight soft"><div class="wrap"><div class="pager">' + (f'<a href="{R}{prv[0]}"><small>← Previous</small><b>{prv[1]}</b></a>' if prv else '<span></span>') + (f'<a class="next" href="{R}{nxt[0]}"><small>Next →</small><b>{nxt[1]}</b></a>' if nxt else '<span></span>') + '</div><div class="btns"><button class="btn line" data-share>Share this page</button><a class="btn line" href="#main">Back to top</a></div></div></section>'
    nav = ''.join(f'<a href="{R}{s}"{" aria-current=page" if k == key else ""}>{t}</a>' for s, t, k in NAV)
    katex = (f'<link rel="stylesheet" href="{R}assets/vendor/katex/katex.min.css">'
             f'<script defer src="{R}assets/vendor/katex/katex.min.js"></script>'
             f'<script defer src="{R}assets/vendor/katex/auto-render.min.js"></script>') if math else ''
    doc = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{SITE}{slug}">
<meta property="og:type" content="website">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{SITE}{slug}">
<meta property="og:image" content="{SITE}assets/img/share.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#05070d">
<link rel="icon" href="/favicon.png">
<link rel="apple-touch-icon" href="{R}assets/img/icon-180.png">
<link rel="manifest" href="{R}manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="El Niño 2026">
<link rel="preload" href="{R}assets/fonts/inter-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{R}assets/site.css?v={V}">
{katex}
<script defer src="{R}assets/site.js?v={V}"></script>
<script defer src="{R}assets/universe.js?v={V}"></script>
<script data-goatcounter="https://sahillab.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body data-page="{key}">
<canvas id="universe" aria-hidden="true"></canvas>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="{R}">SAHIL LAB <span>EL NIÑO 2026</span></a>
<nav class="nav" aria-label="Sections">{nav}</nav>
<span class="here">{here}</span>
</div></header>
<main id="main">
{body}
{pager}
</main>
<footer class="foot"><div class="wrap">
<div>
<img src="{R}assets/img/sahil-lab-logo.webp" alt="Sahil Lab" width="190" height="95">
<p>A research brief from our lab. Live numbers come from NOAA files, refreshed every day. Last refresh: <span data-v="updated">…</span>.</p>
<small>The ocean-heat and wind graphics on the globe and in the film are schematic illustrations. Earth imagery: NASA Blue Marble. Impacts are odds, not guarantees. For decisions, follow your national weather service.</small>
</div>
<div>
<ul>{''.join(f'<li><a href="{R}{s}">{t}</a></li>' for s, t, k in NAV)}</ul>
<small><a href="/">sahiljangra12.github.io</a> · Sahil Lab, Baltimore</small>
</div>
</div></footer>
<nav class="tabbar" aria-label="Quick sections">{tabs}<button id="more" aria-expanded="false" aria-controls="sheet"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/></svg>More</button></nav>
<div class="sheet-bg"></div>
<div class="sheet" id="sheet" role="dialog" aria-label="All sections">{sheet}<button data-share>Share this page <span>↗</span></button></div>
<script src="https://sahiljangra12.github.io/assets/lab/lab-bar.js" defer></script></body>
</html>
'''
    d = os.path.join(OUT, slug); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(doc)

def hero(kicker, h1, lede):
    return f'<section class="dark page-hero"><div class="wrap"><p class="kicker">{kicker}</p><h1{" style=\"text-indent:-.42em\"" if h1[0] == "“" else ""}>{h1}</h1><p class="lede" style="margin-top:20px">{lede}</p></div></section>'

# ---------------------------------------------------------------- home
home = f'''
<section class="dark hero">
<canvas id="earth" aria-hidden="true"></canvas>
<div class="wrap"><div class="copy">
<p class="live" data-live hidden><i></i><span>LIVE · Niño-3.4 this week <b data-v="week">…</b> · week of <span data-v="week-date">…</span></span></p>
<p class="kicker">Earth science brief · from our lab</p>
<h1>The wind that <em>turned around.</em></h1>
<p class="lede" style="margin-top:22px">Along the equator the Pacific trade winds almost always blow east to west. In 2026 they reversed, warm water surged east, and a very strong El Niño is now peaking. This site tracks it live and explains what it means for you.</p>
<div class="btns"><a class="btn primary" href="{R}tracker/">Open the live tracker</a><a class="btn ghost" href="{R}where/">What it means where you live</a></div>
</div></div>
</section>

<section class="dark band tight after-hero"><div class="wrap">
<div class="stats flush">
<div class="stat"><span class="tag live-t">Live</span><b data-v="week">…</b><span>Central Pacific, warmer than normal this week</span><small>NOAA WEEKLY NIÑO-3.4 · <span data-v="week-date">…</span></small></div>
<div class="stat"><span class="tag live-t">Live</span><b data-v="roni">…</b><span>NOAA&rsquo;s official three-month index (RONI), <span data-v="roni-rank">…</span> since 1950. On the older ONI: <span data-v="oni">…</span>, <span data-v="oni-rank">…</span></span><small>NOAA RONI · <span data-v="roni-season">…</span></small></div>
<div class="stat"><span class="tag cited">Forecast</span><b>81%+</b><span>Odds it stays strong to very strong through January–March 2027</span><small>NOAA CPC · 10 DEC 2026</small></div>
<div class="stat"><span class="tag cited">Early estimate</span><b>49 million</b><span>More people facing acute hunger by the end of 2027</span><small>FAO · WFP, VIA WMO</small></div>
</div>
</div></section>

<section class="band"><div class="wrap">
<p class="kicker">Right now</p>
<h2>How warm is the central Pacific?</h2>
<p class="lede">Scientists watch one patch of ocean, called Niño-3.4. When it stays at least 0.5 °C warmer than normal, it is El Niño. Above 2 °C on the three-month index is "very strong".</p>
<div class="chart-box reveal"><h3>Niño-3.4, week by week</h3><p class="sub">Difference from normal sea-surface temperature, last two years. Touch or hover for values.</p><div class="chart" id="c-home"></div><p class="src">SOURCE: NOAA CLIMATE PREDICTION CENTER, WEEKLY OISST INDICES · REFRESHED <span data-v="updated">…</span></p></div>
<div class="btns"><a class="btn line" href="{R}tracker/">See every index</a><a class="btn line" href="{R}analysis/">How it compares with 1982, 1997 and 2015</a></div>
</div></section>

<section class="dark band"><div class="wrap">
<p class="kicker">How it works</p>
<h2>Slide from a normal year to El Niño.</h2>
<p class="lede">A cut through the Pacific along the equator, Asia on the left and the Americas on the right. Drag the slider or tap a button and watch three things change.</p>
<div class="mech reveal" id="mech" style="margin-top:28px">
<svg viewBox="0 0 400 270" role="img" aria-label="Cross-section of the equatorial Pacific showing winds, warm water and rain">
<defs><linearGradient id="g-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0c1730"/><stop offset="1" stop-color="#1b3358"/></linearGradient><linearGradient id="g-warm" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ff8a4c"/><stop offset="1" stop-color="#f0b267"/></linearGradient><radialGradient id="g-pool"><stop offset="0" stop-color="#ff3b1f" stop-opacity=".95"/><stop offset="1" stop-color="#ff3b1f" stop-opacity="0"/></radialGradient></defs>
<rect width="400" height="150" fill="url(#g-sky)"/>
<rect y="150" width="400" height="120" fill="#123a6b"/>
<path id="m-warm" fill="url(#g-warm)" opacity=".92"/>
<ellipse id="m-pool" cy="176" ry="24" fill="url(#g-pool)"/>
<rect y="148" width="400" height="3" fill="#cfe3ff" opacity=".5"/>
<g id="m-up"><path d="M372 246 L372 196 M364 206 L372 196 L380 206" stroke="#8fc0ff" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>
<text id="m-cold" x="356" y="262" font-size="10" fill="#b9d4ff" text-anchor="end" font-family="Inter,sans-serif" font-weight="600">cold water rises</text>
<g id="m-cloud"><ellipse cx="14" cy="52" rx="26" ry="13" fill="#dfe7f5"/><ellipse cx="36" cy="46" rx="22" ry="15" fill="#eef2fa"/><ellipse cx="54" cy="54" rx="20" ry="11" fill="#d5deee"/><path d="M12 72 L8 86 M28 72 L24 86 M44 72 L40 86 M58 72 L54 86" stroke="#8fc0ff" stroke-width="2.4" stroke-linecap="round"/></g>
<g id="m-wind"></g>
<text x="8" y="18" font-size="10.5" fill="#c9d0dd" font-family="Inter,sans-serif" font-weight="700" letter-spacing="1">ASIA · AUSTRALIA</text>
<text x="392" y="18" font-size="10.5" fill="#c9d0dd" text-anchor="end" font-family="Inter,sans-serif" font-weight="700" letter-spacing="1">THE AMERICAS</text>
<text x="8" y="140" font-size="9.5" fill="#9aa4b8" font-family="Inter,sans-serif">surface wind</text>
<text x="8" y="262" font-size="9.5" fill="#b9d4ff" font-family="Inter,sans-serif">deep, cold ocean</text>
</svg>
<div class="row"><div class="seg" role="group" aria-label="Choose a state"><button data-v="0" aria-pressed="true">Normal year</button><button data-v="1" aria-pressed="false">El Niño</button></div><input type="range" min="0" max="100" value="0" aria-label="Slide from a normal year to El Niño"></div>
<div class="read"><div><b>Trade winds</b><span id="m-r1">Strong, east to west</span></div><div><b>Warm water</b><span id="m-r2">Piled up in the west</span></div><div><b>Heavy rain</b><span id="m-r3">Over Indonesia and Australia</span></div></div>
</div>
<p style="color:#9aa4b8;font-size:.88rem;margin-top:14px">A simplified diagram, not to scale and not plotted from data.</p>
</div></section>

<section class="band soft"><div class="wrap">
<p class="kicker">How 2026 unfolded</p>
<h2>From a neutral start to a very strong event.</h2>
<p class="lede">Each card shows what was reported at the time and what NOAA's three-month index stood at.</p>
<div class="tl" tabindex="0" aria-label="Timeline of the 2026 El Niño">
<article><time>January 2026</time><h3>A neutral start</h3><p>After a La Niña year, the tropical Pacific began 2026 near neutral.</p><p class="basis">{a('wmo_apr')}</p><p class="then">Index then: <span data-oni="DJF-2026">…</span></p></article>
<article><time>March–April</time><h3>Westerly wind bursts</h3><p>A run of westerly bursts in the western Pacific, helped by twin cyclones, began pushing warm water east.</p><p class="basis">{a('yale')}</p><p class="then">Index then: <span data-oni="MAM-2026">…</span></p></article>
<article><time>24 April</time><h3>WMO: El Niño is coming</h3><p>WMO said an El Niño was expected to develop from mid-2026, with models strongly aligned.</p><p class="basis">{a('wmo_apr')}</p><p class="then">Index then: <span data-oni="AMJ-2026">…</span></p></article>
<article><time>3 September</time><h3>"Very strong" on the way</h3><p>WMO said El Niño was firmly established and would intensify into a very strong event.</p><p class="basis">{a('wmo_sep')}</p><p class="then">Index then: <span data-oni="JAS-2026">…</span></p></article>
<article><time>October</time><h3>Winds reversed for months</h3><p>Some western Pacific islands reported westerly winds for months, not the usual short bursts.</p><p class="basis">{a('swell')}</p><p class="then">Index then: <span data-oni="ASO-2026">…</span></p></article>
<article><time>12 November</time><h3>NOAA: still strengthening</h3><p>NOAA said El Niño continued to strengthen, with a strong to very strong event likely.</p><p class="basis">{a('cpc', 'NOAA CPC discussion')}</p><p class="then">Index then: <span data-oni="SON-2026">…</span></p></article>
<article><time>10 December</time><h3>Near the peak</h3><p>NOAA expects the peak within a month or two. WMO says the event will last until at least March 2027.</p><p class="basis">{a('wmo')}</p><p class="then">Latest index: <span data-oni="latest">…</span></p></article>
</div>
<p class="swipe">Swipe or scroll sideways for more.</p>
</div></section>

<section class="dark band"><div class="wrap split">
<div>
<p class="kicker">The film</p>
<h2>The whole story in under two minutes.</h2>
<p class="lede" style="margin-top:18px">How the trade winds flipped, what the numbers say, where floods and droughts are landing, and what shifts over the United States this winter.</p>
<p style="color:#9aa4b8;font-size:.92rem;margin-top:18px">Narrated, with captions. The ocean and wind graphics are schematic illustrations, not plotted data.</p>
</div>
<div class="film reveal"><video controls playsinline preload="none" poster="{R}assets/img/film-poster.webp"><source src="{R}assets/video/elnino-2026-film.mp4" type="video/mp4"></video></div>
</div></section>

<section class="band soft"><div class="wrap">
<p class="kicker">Explore</p>
<h2>Six ways in.</h2>
<div class="cards">
<a class="card reveal" href="{R}where/"><span class="n">01</span><h3>Where you live</h3><p>Region by region: what is shifting, how sure it is, and one thing to do.</p><span class="go">Find your region →</span></a>
<a class="card reveal" href="{R}myths/"><span class="n">02</span><h3>Five myths</h3><p>No, it is not the same weather everywhere, and it is not a storm.</p><span class="go">Check the myths →</span></a>
<a class="card reveal" href="{R}numbers/"><span class="n">03</span><h3>Two numbers that disagree</h3><p>"Strongest since 1950" and "1 in 4 odds of a record" are both right. Here is why.</p><span class="go">See the two rulers →</span></a>
<a class="card reveal" href="{R}food/"><span class="n">04</span><h3>Food and farming</h3><p>What a strong El Niño tends to do to rice, wheat, maize and soybeans.</p><span class="go">Read the crop brief →</span></a>
<a class="card reveal" href="{R}tracker/"><span class="n">05</span><h3>Live tracker</h3><p>Every NOAA index, refreshed daily, with what changed since last time.</p><span class="go">Open the tracker →</span></a>
<a class="card reveal" href="{R}analysis/"><span class="n">06</span><h3>Our analysis</h3><p>This event against the three very strong ones before it, computed from the raw index.</p><span class="go">See what we found →</span></a>
</div>
</div></section>

<section class="band"><div class="wrap">
<p class="kicker">Words you will see</p>
<h2>A one-minute glossary.</h2>
<div class="gloss">
<details><summary>El Niño</summary><p>A months-long warming of the central and eastern tropical Pacific, with weaker trade winds above it. It shifts rainfall and temperature patterns around the world.</p></details>
<details><summary>Trade winds</summary><p>The steady winds that blow from east to west along the equator. When they weaken or reverse, warm water spreads east.</p></details>
<details><summary>Niño-3.4</summary><p>The patch of the central Pacific (5°N–5°S, 170°W–120°W) that scientists use as the main thermometer for El Niño.</p></details>
<details><summary>Anomaly</summary><p>The difference from normal. "+2 °C" means two degrees warmer than the long-term average for that time of year.</p></details>
<details><summary>ONI</summary><p>The Oceanic Niño Index: the Niño-3.4 anomaly averaged over three months. 0.5 °C or more is El Niño. 2.0 °C or more is very strong.</p></details>
<details><summary>Relative ONI</summary><p>The ONI with the warmth of the whole tropical ocean taken out, leaving only how much warmer the patch is than its surroundings.</p></details>
<details><summary>Jet stream</summary><p>A fast river of air high above the ground that steers storms. El Niño tends to pull it south over North America in winter.</p></details>
<details><summary>La Niña</summary><p>The opposite phase: a cooler central Pacific and stronger trade winds. It often follows a strong El Niño.</p></details>
</div>
</div></section>

<section class="band soft"><div class="wrap narrow prose">
<p class="kicker">What to do</p>
<h2>Three things worth doing this month.</h2>
<ul>
<li><b>Check your own seasonal outlook.</b> Your national weather service publishes one. El Niño shifts the odds differently in every region.</li>
<li><b>Know your flood or drought risk.</b> In wetter zones, check drainage and insurance before the storms. In drier zones, plan water early.</li>
<li><b>Treat it as odds.</b> Even with a very strong event, NOAA says the expected impacts are more likely, not guaranteed.</li>
</ul>
<div class="note"><b>How to read this site</b>Numbers marked <span class="tag live-l">Live</span> are read from NOAA files every day. Everything else is cited to its source on the <a href="{R}sources/">sources page</a>. The three actions above are our own general suggestions.</div>
</div></section>
'''
page('', 'home', 'El Niño 2026: the wind that turned around · Sahil Lab', 'A live tracker and plain-language guide to the very strong 2026–27 El Niño: what it is, where it lands, and what to do.', home)

# ---------------------------------------------------------------- where you live
REG = [
 ('wet', 'us wet', 'United States · South', 'A wetter winter is favoured', 'From California across Texas and along the Gulf and Atlantic coasts, the jet stream is expected to shift south and steer more storms your way.', 'Seasonal outlook', a('nws', 'NOAA winter outlook, 19 Nov 2026'), 'Know your flood risk, clear gutters and drains, and check your cover before the storms. In the US a new flood policy usually takes 30 days to start.'),
 ('dry', 'us', 'United States · North', 'A milder winter is favoured', 'Across the northern states, warmer-than-average temperatures are more likely. A disturbed polar vortex could still send cold spells into the East.', 'Seasonal outlook', a('nws', 'NOAA winter outlook, 19 Nov 2026'), 'Expect less reliable snow and plan for water supply and winter business accordingly. Keep cold-snap plans in place.'),
 ('mix', 'us', 'United States · Great Plains', 'Calmer winds are possible', 'Persistent high pressure may lower average wind speeds, which would limit wind generation in the SPP and MISO grids.', 'Industry outlook', a('iir'), 'If you plan or buy power, budget for lower wind output this winter.'),
 ('wet', 'americas wet', 'Peru and Ecuador', 'Floods, with states of emergency', 'Heavy rain and flooding have already led both countries to declare states of emergency.', 'Observed', a('wmo'), 'Follow your national meteorological service and local civil-defence warnings. Know your evacuation route.'),
 ('wet', 'americas wet', 'Chile', 'Record rainfall', 'Chile has reported rainfall records, and estimates about US$500 million is needed for reconstruction in Coquimbo.', 'Observed', a('wmo'), 'Stay clear of rivers and slopes after heavy rain, and follow official alerts.'),
 ('dry', 'americas dry', 'Central America, Colombia and Panama', 'Drought measures in force', 'El Salvador, Honduras, Colombia and Panama have issued drought emergency measures or disaster declarations. The Central American dry corridor is a named humanitarian hotspot.', 'Observed', a('wmo'), 'Store and ration water early, and follow planting guidance from your agriculture ministry.'),
 ('dry', 'americas dry', 'Amazon and northern South America', 'Drier, with rising fire activity', 'Below-normal rainfall is forecast, and fire activity in the Amazon is already rising.', 'Seasonal outlook', a('wmo'), 'Avoid open burning, and watch air-quality and fire alerts.'),
 ('wet', 'americas wet', 'South-eastern South America', 'Wetter than normal', 'Above-average rainfall is forecast for the south-east of the continent.', 'Seasonal outlook', a('wmo'), 'Check flood plans in low-lying areas and along rivers.'),
 ('wet', 'africa wet', 'East Africa', 'Wetter than normal, flood concerns', 'The seasonal forecast leans wet. Somalia, Sudan and South Sudan are named humanitarian hotspots.', 'Seasonal outlook', a('wmo'), 'Move stores and livestock off floodplains, and follow national flood warnings.'),
 ('dry', 'africa dry', 'Southern Africa', 'Drier and warmer', 'Forecasts point to less rain and more heat, with crops and water supplies at risk.', 'Seasonal outlook', a('wmo'), 'Plan water and feed early. Ask your extension service about drought-tolerant varieties.'),
 ('dry', 'asia dry', 'South-east Asia and the Pacific islands', 'Hotter and drier', 'Expect warmer conditions with rainfall deficits, heat stress, wildfire risk and marine heatwaves. Fiji has declared drought measures, and Papua New Guinea is a named hotspot.', 'Observed and outlook', a('wmo'), 'Prepare for heat: water, shade and checking on older neighbours. Watch fire and haze alerts.'),
 ('mix', 'asia dry', 'India', 'A weaker monsoon is common, not certain', 'In many El Niño years the June–September monsoon has been weaker than normal, but not in all of them: 1997 brought near-normal rain during a very strong event. We cite no forecast for the 2027 monsoon here.', 'Typical pattern, not a forecast', 'long-term record', 'Wait for the India Meteorological Department\'s monsoon forecast before making planting decisions.'),
]
cards = ''.join(f'''<article class="region {c}" data-g="{g}" id="r{i}"><span class="where">{w}</span><h3>{h}</h3><p>{p}</p><div class="do"><b>One thing to do</b>{act}</div><p class="basis"><b>{basis}</b> · {src}</p></article>''' for i, (c, g, w, h, p, basis, src, act) in enumerate(REG))
PINS = [(-92, 31.5), (-98, 47.5), (-104, 40.5), (-78.5, -4), (-71, -31), (-88, 14), (-60, -5), (-55, -30), (38, 3), (25, -22), (112, 4), (79, 21)]
PCOL = {'wet': '#60a8ff', 'dry': '#ff4e30', 'mix': '#b9a2f5'}
pins_html = ''.join(f'<button class="pin" style="left:{(lo + 180) / 360 * 100:.2f}%;top:{(60 - la) / 120 * 100:.2f}%;--c:{PCOL[REG[i][0]]}" data-to="r{i}" aria-label="{REG[i][2]}: {REG[i][3]}"><span>{REG[i][2].replace("United States · ", "US ")}</span></button>' for i, (lo, la) in enumerate(PINS))
where = hero('01 · Where you live', 'What it means where you live.', 'El Niño does not bring one kind of weather. It pushes rain towards some regions and away from others. Pick yours.') + f'''
<section class="dark band tight" style="padding-top:0"><div class="wrap">
<p style="color:#c9d0dd;margin:0"><b style="color:#fff">Tap a pin</b> to jump to that region. Blue is wetter, red is drier or warmer, purple is mixed.</p>
<div class="map-scroll"><div class="map">{pins_html}</div></div>
<p class="phone-only" style="color:#9aa4b8;font-size:.85rem;margin:10px 0 0">Drag the map sideways to see every region.</p>
</div></section>
<section class="band"><div class="wrap">
<div class="chips" role="group" aria-label="Filter regions">
<button class="chip" data-f="all" aria-pressed="true">All regions</button><button class="chip" data-f="wet" aria-pressed="false">Wetter</button><button class="chip" data-f="dry" aria-pressed="false">Drier</button><button class="chip" data-f="us" aria-pressed="false">United States</button><button class="chip" data-f="americas" aria-pressed="false">Latin America</button><button class="chip" data-f="africa" aria-pressed="false">Africa</button><button class="chip" data-f="asia" aria-pressed="false">Asia-Pacific</button>
</div>
<p class="basis">Blue bar: wetter. Red bar: drier or warmer. Purple: mixed or uncertain. Each card says whether it is already observed, a seasonal forecast, or only a typical pattern.</p>
<div class="regions">{cards}</div>
<div class="note"><b>About the "one thing to do" lines</b>These are our own general suggestions, not instructions from the agencies cited. Official warnings from your national weather service always come first.</div>
</div></section>'''
page('where/', 'where', 'What El Niño 2026 means where you live · Sahil Lab', 'Region by region: what the 2026–27 El Niño is shifting, how certain it is, and one thing to do.', where)

# ---------------------------------------------------------------- myths
MY = [
 ('El Niño brings the same weather everywhere.', 'It does the opposite. The same event is flooding Peru and Ecuador while Central America and Fiji face drought, and the forecast leans wet in East Africa and dry in southern Africa. El Niño moves rainfall around the planet. It does not add or remove it evenly.', a('wmo')),
 ('A very strong El Niño guarantees a disaster where I live.', 'It changes the odds, not the outcome. NOAA says that with a stronger event the expected impacts become more likely, but are still not guaranteed. History agrees: India had near-normal monsoon rain in 1997, during one of the strongest events on record.', a('cpc')),
 ('El Niño is caused by climate change.', 'El Niño is a natural cycle of the Pacific Ocean and atmosphere that has come and gone for thousands of years. What is new is the background: it now plays out on a warmer planet. WMO notes that El Niño does not add new heat to the Earth. It moves stored ocean heat into the air, on top of long-term warming.', a('wmo_state')),
 ('El Niño is a storm.', 'It is not a single weather event. It is a months-long pattern: warmer water across the central and eastern tropical Pacific, with the trade winds weakened or reversed above it. That pattern then nudges storm tracks and rainfall far away.', a('cpc')),
 ('Once the ocean cools, it is over.', 'The impacts lag behind the ocean. WMO expects this event to peak around December and January, but says its effects will continue well beyond that, and expects it to add heat in 2027.', a('wmo')),
]
myths = hero('02 · Myths', 'Five myths about El Niño.', 'Short answers to the things people most often get wrong. Tap a myth to open it.') + '<section class="band"><div class="wrap narrow">' + ''.join(
    f'<details class="myth"{" open" if i == 0 else ""}><summary><span class="m">MYTH {i + 1}</span><span>{q}</span></summary><div class="a"><span class="f">WHAT THE EVIDENCE SAYS</span><p>{ans}</p><p class="basis">Source: {src}</p></div></details>' for i, (q, ans, src) in enumerate(MY)) + f'''
<h2 style="margin-top:56px">Test yourself</h2>
<p class="lede">Five quick questions. Nothing is saved.</p>
<div class="quiz" id="quiz"></div>
</div></section>'''
page('myths/', 'myths', 'Five myths about El Niño · Sahil Lab', 'El Niño is not a storm, not the same everywhere, and not a guarantee. Five common myths, answered with sources.', myths)

# ---------------------------------------------------------------- two numbers
numbers = hero('03 · Two numbers', '“Strongest since 1950” and “1 in 4 odds of a record”. Both are right.', 'The World Meteorological Organization and NOAA are describing the same ocean with two different rulers. Here is how each ruler works, with the live values.') + f'''
<section class="band"><div class="wrap narrow prose">
<h2>The two statements</h2>
<ul>
<li><b>WMO:</b> this is the strongest El Niño since modern records began in 1950. ({a('wmo')})</li>
<li><b>NOAA:</b> the chance of a "historic" event, meaning its relative index reaching 2.5 °C in November–January, is about 1 in 4. ({a('cpc', 'NOAA CPC, 10 Dec 2026')}, as reported by {a('snow', 'SnowBrains')})</li>
</ul>
<p>They sound like a disagreement. They are not, because they measure different things.</p>

<h2>Ruler one: how warm is the patch?</h2>
<p>Start with the Niño-3.4 patch of the central Pacific. Its anomaly is how far the sea surface is from normal:</p>
<div class="formula">$$A_t = T_t - \\bar{{T}}_{{m(t)}}$$<p class="plain"><b>In plain words:</b> anomaly = this month's sea temperature in the patch, minus the usual temperature for that calendar month (a 30-year average).</p></div>
<p>NOAA's headline index, the Oceanic Niño Index or ONI, smooths that over three months:</p>
<div class="formula">$$\\mathrm{{ONI}}_t = \\frac{{A_{{t-1}} + A_t + A_{{t+1}}}}{{3}}$$<p class="plain"><b>In plain words:</b> ONI = the average anomaly of three months in a row.</p></div>

<h2>Ruler two: how warm is the patch compared with everywhere else?</h2>
<p>The whole tropical ocean is warmer than it used to be. So part of any big ONI number is warmth the patch shares with the rest of the tropics. The Relative ONI, or RONI, takes that part out:</p>
<div class="formula">$$\\mathrm{{RONI}}_t = c\\,\\big(\\mathrm{{ONI}}_t - \\bar{{A}}^{{\\,\\text{{tropics}}}}_t\\big)$$<p class="plain"><b>In plain words:</b> RONI = patch warmth minus the average warmth of the whole tropical ocean belt (20°S to 20°N), then rescaled by a constant \\(c\\) so that it swings about as widely as the ONI.</p></div>
<p>The atmosphere responds to contrast: a patch that is warmer than its surroundings. That is why NOAA now leans on the relative index to judge strength.</p>
<h2>Try it</h2>
<p>The top bar is today's real ONI. Drag the slider to change how warm the rest of the tropics is, and watch the contrast shrink or grow.</p>
<div class="demo" id="demo">
<label for="d-s" style="font-weight:700">How much warmer than normal is the rest of the tropics?</label>
<input id="d-s" type="range" min="0" max="120" value="50">
<div class="bars">
<div><span>The patch (ONI)</span><i id="d-p" style="--c:#e8ecf5"></i><b id="d-pv">…</b></div>
<div><span>Rest of the tropics</span><i id="d-t" style="--c:#8b94a6"></i><b id="d-tv">…</b></div>
<div><span>Contrast</span><i id="d-c" style="--c:#ff5a3c"></i><b id="d-cv">…</b></div>
</div>
<div class="btns" style="margin-top:16px"><button class="btn line" id="d-reset">Reset to today's gap</button></div>
<p class="basis" style="margin:12px 0 0">Today's gap between the two indices is <span id="d-gap">…</span>. A simplified picture. The real Relative ONI also rescales the result, so the slider only approximates it.</p>
</div>
</div></section>

<section class="band soft"><div class="wrap">
<p class="kicker">Live</p>
<h2>What each ruler says today</h2>
<div class="stats">
<div class="stat light"><span class="tag live-l">Live</span><b data-v="oni">…</b><span>ONI, <span data-v="oni-rank">…</span> value since 1950</span><small><span data-v="oni-season">…</span></small></div>
<div class="stat light"><span class="tag live-l">Live</span><b data-v="roni">…</b><span>Relative ONI, <span data-v="roni-rank">…</span> value since 1950</span><small><span data-v="roni-season">…</span></small></div>
<div class="stat light"><span class="tag live-l">Live</span><b data-v="gap">…</b><span>The gap: warmth shared with the rest of the tropics</span><small>ONI MINUS RONI</small></div>
<div class="stat light"><span class="tag cited-l">Forecast</span><b>1 in 4</b><span>NOAA's odds that the relative index reaches 2.5 °C</span><small>NOAA CPC · 10 DEC 2026</small></div>
</div>
<div class="chart-box reveal"><h3>The same events, on both rulers</h3><p class="sub">Three-month values since 1980. Watch the two lines separate in recent years.</p><div class="chart" id="c-two"></div><div class="legend" id="l-two"></div><p class="src">SOURCE: NOAA CLIMATE PREDICTION CENTER, ONI AND RONI FILES · REFRESHED <span data-v="updated">…</span></p></div>
<div class="tbl-wrap"><table><thead><tr><th>Ruler</th><th class="num">Latest</th><th>Season</th><th class="num">Old record</th><th>Set in</th><th>Record broken?</th></tr></thead><tbody id="t-two"><tr><td colspan="6">Loading…</td></tr></tbody></table></div>
<p class="lede" id="verdict" style="color:var(--text)"></p>
<div class="note"><b>One more difference</b>WMO's headline also draws on forecasts of sea-surface temperature for the coming months, while the table above uses only values already measured. A forecast and a measurement can differ.</div>
</div></section>'''
page('numbers/', 'numbers', 'Why WMO and NOAA give different El Niño numbers · Sahil Lab', 'Strongest since 1950, or a 1 in 4 chance of a record? The ONI and the Relative ONI explained in plain words, with live values.', numbers, math=True)

# ---------------------------------------------------------------- food
food = hero('04 · Food and farming', 'What a strong El Niño does to food.', 'Harvests rise in some places and fall in others. Here is what long-term research found, where the pressure is building now, and what growers can plan for.') + f'''
<section class="band"><div class="wrap">
<p class="kicker">What research found</p>
<h2>Soybeans tend to gain. Maize, rice and wheat mostly lose.</h2>
<p class="lede">A global study of yields over several decades mapped how each El Niño phase moved the four main crops.</p>
<div class="stats">
<div class="stat light"><span class="tag cited-l">Study</span><b style="color:#3fd3a6">+2.1 to +5.4%</b><span>Soybean: global average yield in El Niño years</span><small>IIZUMI ET AL. 2014</small></div>
<div class="stat light"><span class="tag cited-l">Study</span><b>−4.3 to +0.8%</b><span>Maize, rice and wheat: range of change in El Niño years</span><small>IIZUMI ET AL. 2014</small></div>
<div class="stat light"><span class="tag cited-l">Study</span><b>~60%</b><span>Share of cropland calories these four crops provide</span><small>IIZUMI ET AL. 2014</small></div>
<div class="stat light"><span class="tag cited-l">Early estimate</span><b>49 million</b><span>More people in acute food insecurity by the end of 2027</span><small>FAO · WFP, VIA WMO</small></div>
</div>
<p class="src">SOURCE: {a('iizumi')} · {a('wmo')}</p>
</div></section>
<section class="band soft"><div class="wrap narrow prose">
<h2>Where the pressure is building now</h2>
<ul>
<li><b>Southern Africa:</b> a drier, warmer season is forecast, with crops and water at risk.</li>
<li><b>Central American dry corridor:</b> drought measures are already in force and it is a named hotspot.</li>
<li><b>Somalia, Sudan, South Sudan and Papua New Guinea:</b> named humanitarian hotspots.</li>
<li><b>South-east Asia and the Pacific:</b> rainfall deficits and heat stress in rice-growing regions.</li>
<li><b>East Africa and south-eastern South America:</b> the risk runs the other way, with flooding during the growing season.</li>
</ul>
<p class="basis">Source: {a('wmo')}. The 49 million figure is a preliminary estimate by the UN food agencies.</p>
<h2>What growers can plan for</h2>
<ul>
<li><b>Read the seasonal forecast before planting.</b> Your meteorological or agriculture service issues one for your district.</li>
<li><b>Spread the risk.</b> Stagger planting dates and mix varieties so one dry or wet spell cannot take the whole crop.</li>
<li><b>In drier zones,</b> ask about drought-tolerant and short-season varieties, and store water early.</li>
<li><b>In wetter zones,</b> clear field drains and keep seed and stores above flood level.</li>
<li><b>Ask about cover.</b> Crop and weather insurance usually has to be bought before the season starts.</li>
</ul>
<div class="note"><b>Please note</b>The planning points are general good practice, written by us. They are not taken from the study or from WMO, and they are no substitute for local agronomic advice.</div>
<h2>Why households everywhere should care</h2>
<p>Most people feel a bad harvest through prices, not empty fields. When several exporting regions have a poor season at once, staple prices can rise far from where the weather hit. We do not forecast prices here.</p>
</div></section>'''
page('food/', 'food', 'El Niño 2026, food and farming · Sahil Lab', 'How a strong El Niño tends to move rice, wheat, maize and soybean yields, where food pressure is building now, and what growers can plan for.', food)

# ---------------------------------------------------------------- tracker
tracker = hero('05 · Live tracker', 'The El Niño tracker.', 'Every NOAA index for this event, read from the agency\'s files once a day. Last refresh: <b data-v="updated">…</b>.') + f'''
<section class="band"><div class="wrap">
<div class="stats" style="margin-top:0">
<div class="stat light"><span class="tag live-l">Live</span><b data-v="week">…</b><span>Niño-3.4 this week</span><small>WEEK OF <span data-v="week-date">…</span></small></div>
<div class="stat light"><span class="tag live-l">Live</span><b data-v="oni">…</b><span>ONI, three-month index</span><small><span data-v="oni-season">…</span></small></div>
<div class="stat light"><span class="tag live-l">Live</span><b data-v="roni">…</b><span>Relative ONI</span><small><span data-v="roni-season">…</span></small></div>
<div class="stat light"><span class="tag live-l">Live</span><b data-v="oni-rank-short">…</b><span>Rank of the latest ONI among <span data-v="oni-count">…</span> values since 1950</span><small>COMPUTED HERE</small></div>
</div>
<h2 style="margin-top:56px">What changed</h2>
<ul class="prose" id="changed" style="font-size:1.08rem;max-width:46em;padding-left:1.2em"><li>Loading…</li></ul>
<h2 style="margin-top:48px">How strong is it?</h2>
<p class="lede">NOAA's strength bands for the three-month index, with the peaks of the three earlier very strong events.</p>
<div class="meter" id="meter" aria-label="Strength meter"></div>
<div class="chart-box reveal"><h3>The Pacific, week by week</h3><p class="sub">Difference from normal. Red zone: El Niño. Blue zone: La Niña. Choose a time span and switch regions on or off.</p>
<div class="ctrl"><div class="seg" id="s-weekly" role="group" aria-label="Time span"><button data-v="52" aria-pressed="false">1 year</button><button data-v="104" aria-pressed="true">2 years</button><button data-v="260" aria-pressed="false">5 years</button></div>
<div id="g-weekly" style="display:flex;flex-wrap:wrap;gap:8px"><button class="tog" data-v="nino34" aria-pressed="true" style="--c:#ff5a3c"><i></i>Niño-3.4</button><button class="tog" data-v="nino12" aria-pressed="false" style="--c:#ffb347"><i></i>Niño-1+2</button><button class="tog" data-v="nino3" aria-pressed="false" style="--c:#b9a2f5"><i></i>Niño-3</button><button class="tog" data-v="nino4" aria-pressed="false" style="--c:#60a8ff"><i></i>Niño-4</button></div></div>
<div class="chart" id="c-weekly"></div><p class="src">SOURCE: NOAA CPC WEEKLY OISST INDICES</p></div>
<h2 style="margin-top:48px">The four ocean regions this week</h2>
<p class="lede">Warmth in the far east, off South America, drives the coastal floods. The central Pacific drives the worldwide pattern.</p>
<div class="tbl-wrap"><table><thead><tr><th>Region</th><th>Where</th><th class="num">This week</th><th class="num">Change in 4 weeks</th></tr></thead><tbody id="t-regions"><tr><td colspan="4">Loading…</td></tr></tbody></table></div>
<div class="chart-box reveal"><h3>The long view</h3><p class="sub">Three-month index (ONI). Every earlier El Niño and La Niña, with this event at the right-hand end.</p>
<div class="ctrl"><div class="seg" id="s-oni" role="group" aria-label="Start year"><button data-v="1950" aria-pressed="true">Since 1950</button><button data-v="1980" aria-pressed="false">Since 1980</button><button data-v="2010" aria-pressed="false">Since 2010</button></div></div>
<div class="chart" id="c-oni"></div><p class="src">SOURCE: NOAA CPC OCEANIC NIÑO INDEX (ERSSTv5)</p></div>
</div></section>
<section class="band" style="padding-top:0"><div class="wrap">
<p class="kicker">What happens next</p>
<h2>The forecast from here.</h2>
<p class="lede">NOAA expects the peak within the next month or two, weakening through the northern spring and easing toward neutral by summer 2027. WMO's odds that El Niño conditions are still in place:</p>
<div class="odds"><div><span>Through March</span><i style="--p:99%"></i><b>~100%</b></div><div><span>February–April</span><i style="--p:90%"></i><b>90%</b></div><div><span>March–May</span><i style="--p:80%"></i><b>80%</b></div></div>
<p class="basis">Sources: {a('wmo')} · {a('snow', 'NOAA 10 December update, via SnowBrains')}. Past very strong events were followed by a swing to the cool side within a year: see <a href="{R}analysis/">our analysis</a>.</p>
</div></section>
<section class="band soft"><div class="wrap">
<h2>The data feed</h2>
<p class="lede">A scheduled job reads these public NOAA files every day at 13:17 UTC. If a file is unavailable, the last good copy is kept and nothing is estimated.</p>
<div class="tbl-wrap"><table><thead><tr><th>Series</th><th>Today's read</th><th>Latest value dated</th><th>File</th></tr></thead><tbody id="feed"><tr><td colspan="4">Loading…</td></tr></tbody></table></div>
<div class="note"><b>Why the numbers differ between series</b>NOAA publishes this index from more than one ocean dataset (OISST weekly, ERSSTv5 for the ONI, HadISST1 at NOAA PSL) and over different time windows. A single hot week can sit well above the three-month average. Compare like with like.</div>
<p>NOAA's written outlook is updated around the second Thursday of each month: {a('cpc', 'ENSO Diagnostic Discussion')}.</p>
</div></section>'''
page('tracker/', 'tracker', 'Live El Niño tracker · Sahil Lab', 'NOAA\'s El Niño indices, refreshed daily: weekly Niño-3.4, the ONI since 1950, the Relative ONI and what changed.', tracker)

# ---------------------------------------------------------------- analysis
analysis = hero('06 · Our analysis', 'This event against the three before it.', 'Only three El Niños since 1950 reached "very strong": 1982–83, 1997–98 and 2015–16. We lined this one up against them using NOAA\'s raw index. Everything on this page is computed in your browser from today\'s data.') + f'''
<section class="band"><div class="wrap">
<p class="kicker">What we found</p>
<h2>Findings, written from today's numbers</h2>
<ul class="prose" id="findings" style="font-size:1.08rem;max-width:50em;padding-left:1.2em"><li>Loading…</li></ul>
<div class="chart-box reveal"><h3>Four very strong El Niños, side by side (<span id="ruler-name">ONI</span>)</h3>
<div class="ctrl"><div class="seg" id="s-ruler" role="group" aria-label="Which index"><button data-v="oni" aria-pressed="true">ONI</button><button data-v="roni" aria-pressed="false">Relative ONI</button></div>
<div id="g-events" style="display:flex;flex-wrap:wrap;gap:8px"><button class="tog" data-v="1982" aria-pressed="true" style="--c:#b9a2f5"><i></i>1982–83</button><button class="tog" data-v="1997" aria-pressed="true" style="--c:#60a8ff"><i></i>1997–98</button><button class="tog" data-v="2015" aria-pressed="true" style="--c:#3fd3a6"><i></i>2015–16</button></div>
<label for="pick-year">Add another El Niño:</label><select id="pick-year"><option value="0">None</option></select></div><p class="sub">ONI through the onset year and the year after ("+1"). Each point is a three-month average, labelled by its middle month. The red line is 2026–27 so far.</p><div class="chart" id="c-events"></div><div class="legend" id="l-events"></div><p class="src">SOURCE: NOAA CPC OCEANIC NIÑO INDEX · COMPUTED BY SAHIL LAB · REFRESHED <span data-v="updated">…</span></p></div>
<h2 style="margin-top:48px">The four events in numbers</h2>
<div class="tbl-wrap"><table><thead><tr><th>Event</th><th class="num">Peak ONI (°C)</th><th>Peak season</th><th class="num">Peak RONI (°C)</th><th class="num">ONI − RONI</th><th class="num">Spring-to-autumn rise</th><th class="num">One year later</th></tr></thead><tbody id="t-events"><tr><td colspan="7">Loading…</td></tr></tbody></table></div>
<h2 style="margin-top:48px">The ten highest ONI values on record</h2>
<div class="tbl-wrap" style="max-width:520px"><table><thead><tr><th class="num">Rank</th><th>Season</th><th class="num">ONI</th></tr></thead><tbody id="t-top"><tr><td colspan="3">Loading…</td></tr></tbody></table></div>
</div></section>
<section class="band soft"><div class="wrap narrow prose">
<h2>How we did it</h2>
<p>We used NOAA's three-month Oceanic Niño Index (ONI) and Relative ONI, unchanged. For each event we took the onset year and the year after, and read off four things.</p>
<div class="formula">$$\\text{{peak}} = \\max_{{t \\in \\text{{event}}}} \\mathrm{{ONI}}_t$$<p class="plain"><b>In plain words:</b> the peak is the highest three-month value between May–July of the onset year and April–June of the next.</p></div>
<div class="formula">$$\\Delta = \\mathrm{{ONI}}_{{\\text{{Sep–Nov}}}} - \\mathrm{{ONI}}_{{\\text{{Mar–May}}}}$$<p class="plain"><b>In plain words:</b> the rise is how much the index climbed from spring to autumn of the onset year.</p></div>
<div class="formula">$$\\text{{gap}} = \\mathrm{{ONI}}_{{\\text{{peak}}}} - \\mathrm{{RONI}}_{{\\text{{peak}}}}$$<p class="plain"><b>In plain words:</b> the gap is the part of the patch's warmth that the rest of the tropics shares. See <a href="{R}numbers/">the two rulers</a>.</p></div>
<h2>Limits</h2>
<ul>
<li><b>Three earlier cases.</b> Any pattern across three events is a description, not a law.</li>
<li><b>This event is unfinished.</b> Its row says "so far" and will change as NOAA adds seasons.</li>
<li><b>One index.</b> The ONI describes the ocean. It does not measure impacts on land.</li>
<li><b>Revisions.</b> NOAA revises recent values as more observations arrive, so recent numbers can move slightly.</li>
</ul>
<h2>Next from our lab</h2>
<ul>
<li>How Baltimore winters differed in past strong El Niño years.</li>
<li>How United States wind power output moved in past El Niño winters.</li>
</ul>
<p class="basis">These two are planned and not yet published.</p>
</div></section>'''
page('analysis/', 'analysis', 'How El Niño 2026 compares with 1982, 1997 and 2015 · Sahil Lab', 'An original comparison of the 2026–27 El Niño with the three very strong events before it, computed live from NOAA\'s index.', analysis, math=True)

# ---------------------------------------------------------------- sources
lst = ''.join(f'<li>{a(k)}</li>' for k in ['cpc', 'snow', 'wmo', 'wmo_sep', 'wmo_state', 'nws', 'iir', 'yale', 'swell', 'swe', 'iizumi'])
sources = hero('Sources and method', 'Where every number comes from.', 'Live numbers come straight from NOAA files. Everything else is cited below. Here is also what this site does not know.') + f'''
<section class="band"><div class="wrap narrow prose">
<h2>Live data</h2>
<ul>
<li><a href="https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt" rel="noopener">NOAA CPC Oceanic Niño Index</a> (three-month, ERSSTv5)</li>
<li><a href="https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt" rel="noopener">NOAA CPC Relative ONI</a></li>
<li><a href="https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for" rel="noopener">NOAA CPC weekly Niño indices</a> (OISST)</li>
<li><a href="https://psl.noaa.gov/data/correlation/nina34.anom.data" rel="noopener">NOAA PSL monthly Niño-3.4</a> (HadISST1)</li>
</ul>
<p>A scheduled job copies these files into this site once a day. The code is public: <a href="https://github.com/sahiljangra12/sahiljangra12.github.io/tree/main/tools/elnino" rel="noopener">tools/elnino</a>. Last refresh: <span data-v="updated">…</span>.</p>
<h2>Reports and studies cited</h2>
<ul>{lst}</ul>
<h2>What to keep in mind</h2>
<ul>
<li><b>The globe graphics are schematic.</b> The ocean-heat and wind animations in the film and on the home page are illustrations, not plotted data. Earth imagery is NASA Blue Marble.</li>
<li><b>One figure rests on a secondary source.</b> The "strongest westerly wind anomaly in 86 years" comes from a weather site's ranking of ERA5 reanalysis over two months, not from NOAA or WMO.</li>
<li><b>The 49 million figure is preliminary.</b> It is an early estimate by FAO and WFP, reported by WMO.</li>
<li><b>NOAA's December odds are quoted through news coverage</b> of the 10 December 2026 discussion.</li>
<li><b>Advice is ours.</b> The "what to do" lines are general suggestions written by our lab, not official guidance.</li>
<li><b>Odds, not guarantees.</b> A very strong El Niño shifts the chances. Local outcomes still vary.</li>
</ul>
<h2>About</h2>
<p>This is a research brief from Sahil Lab in Baltimore. Questions or corrections: <a href="mailto:sfnu1@jh.edu">sfnu1@jh.edu</a>.</p>
</div></section>'''
page('sources/', 'sources', 'Sources and method · El Niño 2026 · Sahil Lab', 'Data files, reports and caveats behind the El Niño 2026 project site.', sources)
print('built', len(NAV), 'pages into', os.path.normpath(OUT))
