# Companies

Independent research and work samples for companies I'm talking with. Each company has its own folder under `docs/`, and GitHub Pages serves `docs/` from `main`.

| Company | Folder | What's there |
|---|---|---|
| Nava PBC | `docs/nava/` | FinOps work samples: spend dashboard, monthly spend review deck, FY27 forecast, governance and billing controls, two public-data research decks |

## Show or hide a company

Each company has a `visibility` setting in `companies.json`:

- `listed`: published and shown on the home page
- `unlisted`: published but not on the home page (anyone with the direct link can still open it)
- `hidden`: taken off the site. Its folder moves to `hidden/`, which is not committed. Switch it back and rerun to restore it.

Then run `python3 tools/build_hub.py`, commit and push.

Note: the repository is public, so anything committed (including git history) can be read on GitHub. Hidden means "not on the site", not "secret".

## Add a company

1. Put its pages in `docs/<slug>/` with an `index.html`.
2. Add an entry to `companies.json`.
3. Run `python3 tools/build_hub.py`.

## Nava: data note

Program names, award IDs and federal obligations are real public data from USAspending.gov. All cloud, tool and AI spend, budgets, invoices and ledger figures are synthetic. Revenue and margin figures about Nava are estimates from public information. Not affiliated with or endorsed by Nava PBC. Rebuild with `python3 tools/build_nava.py /path/to/finops`.
