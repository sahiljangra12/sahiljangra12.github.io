# sahiljangra12.github.io

- `docs/portfolio.html` is the single source of the main site. After editing it, run `python3 tools/build_pages.py`, then `python3 tools/check_site.py`.
- `tools/build_pages.py` + `tools/build_real.py` write every address (`docs/index.html`, `docs/<address>/index.html`, `docs/404.html`, `docs/sitemap.xml`) as a real page and bundle all styles into `docs/app/site.<hash>.css`. Never edit those generated files by hand.
- Links inside portfolio.html keep the app's `#hash` form (`#research`, `#s-grid`); the builder turns them into real page addresses.
- `docs/assets/lab/lab-bar.js` is the shared Sahil Lab header and footer loaded by every project site.
- Commits: author `Sahil <sfnu1@jh.edu>`, no AI attribution trailers.
- Data AI Studio is not in this repo. It lives in `sahiljangra12/data-ai-studio` (app in its `docs/`, served at `/data-ai-studio/`); make Studio changes there, never recreate `docs/data-ai-studio/` here.
- The site is served at https://sahillab.com (docs/CNAME); `SITE` in tools/build_pages.py must match it. Project sites are reached at sahillab.com/<repo>/ and Datawise at learn.sahillab.com.

## GitHub Pages domain

Keep `docs/CNAME` tracked at this exact path with only `sahillab.com` (no scheme, slash, whitespace or final newline). Preserve it during rebuilds, cleanup and deployments. Keep `.github/workflows/protect-cname.yml` intact. Before committing or pushing, verify the staged file with `test "$(git rev-parse :docs/CNAME)" = "$(printf %s sahillab.com | git hash-object --stdin)"`. If it differs, resolve the discrepancy before publishing. For an explicitly requested domain migration, update the workflow, both instruction files and the domain together.
