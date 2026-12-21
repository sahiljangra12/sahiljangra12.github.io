# sahiljangra12.github.io

- `docs/portfolio.html` is the single source of the main site. After editing it, run `python3 tools/build_pages.py`, then `python3 tools/check_site.py`.
- `tools/build_pages.py` + `tools/build_real.py` write every address (`docs/index.html`, `docs/<address>/index.html`, `docs/404.html`, `docs/sitemap.xml`) as a real page and bundle all styles into `docs/app/site.<hash>.css`. Never edit those generated files by hand.
- Links inside portfolio.html keep the app's `#hash` form (`#research`, `#s-grid`); the builder turns them into real page addresses.
- `docs/assets/lab/lab-bar.js` is the shared Sahil Lab header and footer loaded by every project site.
- Commits: author `Sahil <sfnu1@jh.edu>`, no AI attribution trailers.
- Data AI Studio is not in this repo. It lives in `sahiljangra12/data-ai-studio` (app in its `docs/`, served at `/data-ai-studio/`); make Studio changes there, never recreate `docs/data-ai-studio/` here.
