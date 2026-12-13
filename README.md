# Companies

Independent research and work samples for companies I'm talking with. Each company has its own folder under `docs/`.

**Live site:** https://companies.hoylephilc.workers.dev (Cloudflare Workers, deployed from this repo with `npx wrangler deploy --assets=./docs --name=companies`).

| Company | Folder | What's there |
|---|---|---|
| Nava PBC | `docs/nava/` | FinOps work samples: spend dashboard, monthly spend review deck, FY27 forecast, governance and billing controls, data-flow map. The two Nava research decks are kept in `private/nava-research/` (not deployed) |

## Code

The Python pipeline that builds the Nava work samples is in `pipeline/`. See [`pipeline/HOW_TO_RUN.md`](pipeline/HOW_TO_RUN.md). `pipeline/` sits outside `docs/`, so it is never deployed to the website.

## Show or hide a company

Each company has a `visibility` setting in `companies.json`:

- `listed`: published and shown on the home page
- `unlisted`: published but not on the home page (anyone with the direct link can still open it)
- `hidden`: taken off the site. Its folder moves to `hidden/`, which is not committed. Switch it back and rerun to restore it.

Then run `python3 tools/build_hub.py`, commit and push.

The repository is private, so a hidden company's files stay out of public view.

## Add a company

1. Put its pages in `docs/<slug>/` with an `index.html`.
2. Add an entry to `companies.json`.
3. Run `python3 tools/build_hub.py`.

## Nava: data note

Program names, award IDs and federal obligations are real public data from USAspending.gov. All cloud, tool and AI spend, budgets, invoices and ledger figures are synthetic. Revenue and margin figures about Nava are estimates from public information. Not affiliated with or endorsed by Nava PBC. Rebuild with `python3 tools/build_nava.py /path/to/finops`.
