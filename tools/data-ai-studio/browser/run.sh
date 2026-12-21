#!/usr/bin/env bash
# The studio in headless Chromium against a stand-in Data AI service. Spends nothing.
# Needs: python3 with playwright (and chromium), reportlab and python-docx; node.  Use (from the repository root):  bash tools/data-ai-studio/browser/run.sh
cd "$(dirname "$0")/../../.."
python3 tools/stamp_assets.py --check docs/data-ai-studio/index.html || exit 1
(cd docs/data-ai-studio && exec python3 -m http.server 8766 >/dev/null 2>&1) & site=$!
node tools/data-ai-studio/browser/stand_in.mjs >/dev/null 2>&1 & fn=$!
trap 'kill $site $fn 2>/dev/null' EXIT
for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:8767/api/data-ai && curl -s -o /dev/null http://localhost:8766/ && break; sleep 0.5; done
python3 tools/data-ai-studio/browser/test_studio.py; a=$?
python3 tools/data-ai-studio/browser/test_own_model.py; b=$?   # Sahil Lab Data AI, the studio's own model
python3 tools/data-ai-studio/browser/test_workspace.py; c=$?
python3 tools/data-ai-studio/browser/test_free.py; d=$?
python3 tools/data-ai-studio/browser/check_models.py || exit 1
python3 tools/data-ai-studio/browser/test_analyst.py || exit 1
python3 tools/data-ai-studio/browser/test_ocr.py; e=$?       # text in pictures and scans, read on the device
python3 tools/data-ai-studio/browser/test_sql.py; f=$?       # SQL with DuckDB, on the device
python3 tools/data-ai-studio/browser/test_cpu_model.py; g=$?  # the on-device model without WebGPU (wllama)
python3 tools/data-ai-studio/browser/test_charts.py; h=$?    # charts drawn with Vega-Lite
python3 tools/data-ai-studio/browser/test_report.py; i=$?    # typeset reports (Typst)
python3 tools/data-ai-studio/browser/test_cloud_choice.py; j=$?  # choosing cloud AI when a question needs it
python3 tools/data-ai-studio/browser/test_formats.py; k=$?   # every kind of data file opens
python3 tools/data-ai-studio/browser/test_sheet.py; l=$?     # the spreadsheet: formulas, fill, sort, filter, pivot
python3 tools/data-ai-studio/browser/test_code.py; m=$?      # Stata, R and Python consoles
python3 tools/data-ai-studio/browser/test_dash.py; n=$?      # dashboards and cross-filtering
python3 tools/data-ai-studio/browser/test_doc_friendly.py; o=$?  # a document chat without AI still answers kindly
python3 tools/data-ai-studio/browser/test_learn.py; q=$?     # learning on the device: taught words, thumbs, remembered questions
python3 tools/data-ai-studio/browser/test_share.py; r=$?     # an analysis shared as a link, with no server
python3 tools/data-ai-studio/browser/test_script.py; s=$?     # script files are run on the open table; matplotlib figures
python3 tools/data-ai-studio/browser/test_overview.py; t=$?   # the first look at a table: dictionary, quality, recommendations
python3 tools/data-ai-studio/browser/test_about.py; z1=$?      # "About this file": the AI explains an opened file first
python3 tools/data-ai-studio/browser/test_zip.py; z2=$?        # zip files: the right file inside, documents opened as documents
python3 tools/data-ai-studio/browser/test_workspace_ai.py; z3=$?  # Stata, SPSS, R and Python consoles: plain English, SPSS syntax, files opening their console
python3 tools/data-ai-studio/browser/test_deep.py; z4=$?     # a deep analysis on its own, with no form and no AI
python3 tools/data-ai-studio/browser/test_live.py; u=$?       # time and weather from live sources, sums and concepts with no model
python3 tools/data-ai-studio/browser/test_deck.py; v=$?       # PowerPoint and LaTeX from a conversation
python3 tools/data-ai-studio/browser/test_models.py; w=$?     # margins, survival, multilevel and survey models in the console
python3 tools/data-ai-studio/browser/test_charts_more.py; x=$? # maps, Sankey flows, chart PDF, ROC curve and forest plot
python3 tools/data-ai-studio/browser/test_eval.py; y=$?       # the evaluation suite: 200+ cases (includes the 105-question routing benchmark)
exit $(( a || b || c || d || e || f || g || h || i || j || k || l || m || n || o || q || r || s || t || u || v || w || x || y || z1 || z2 || z3 || z4 ))
