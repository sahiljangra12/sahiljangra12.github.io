# Permissions

| Service | What for | Access | Duration | Cost | How to revoke |
|---|---|---|---|---|---|
| GitHub Actions, this repository | Scheduled checks | The run's own short-lived token: read code, write the `lab-state` branch | Minutes per run | Free for public repositories | Turn off "Research operations" under Actions |
| Crossref, Europe PMC | New papers | Public, no account | None | Free | Add `literature` to `disabled` in `lab/control.json` |

## Still needed

| What | Why | Cost |
|---|---|---|
| Approval to merge | Schedules only run from `main` | None |
| A free EIA API key, saved as a repository secret in `grid-data-centers` | The download page refuses GitHub's servers | Free |
| An empty private repository `sahil-lab-ops` | A private briefing, drafts and dashboard cannot live in a public repository | Uses the account's free private Actions minutes |
| DNS records, one per division subdomain, and one repository each | A GitHub Pages site can hold one custom domain | None |
| Social media connections | Nothing is ever posted without them | None |
