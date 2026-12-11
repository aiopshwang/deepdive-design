# Security

## What runs on your machine

| File | What it does | Network | Writes |
|---|---|---|---|
| `skills/design/scripts/design.py` | reads galleries, captures reference sites, lifts sections, traces drafts, builds and checks decks | `doctor`, `scout`, `detail` and `capture` fetch the gallery pages, pictures, sites and stylesheets the work needs; `shoot` loads pages in a local headless browser | a ledger folder under `.deepdive/` and the results under `design/` in your project |
| `skills/design/scripts/ledger.py` | deepdive's ledger tool: creates, fills and counts the ledger | only `fetch`, only the URLs passed to it | the ledger and a `sources/` folder next to it |
| `install.py` | links or copies the skill into the skills folders | none | the skills folders, and a marker file in each place it installed to |

All of it is standard-library Python. There are no dependencies and nothing is sent anywhere.

## Things to know before you allow it

- **The tools fetch the URLs they are given.** That includes `localhost` and private network addresses. Treat a permission rule for `design.py` the way you would treat one for `curl`.
- **Fetched pages are untrusted.** Gallery pages and reference sites are saved under `.deepdive/` and then read by the agent. A page can contain text aimed at the agent; this is the same risk as any tool that lets an agent read the web.
- **`shoot` starts a headless browser** with a fresh, throwaway profile, talks to it over a pipe rather than a network port, and closes it when it is done. Your own browser profile is never used.
- **Everything downloaded stays in your project** under `.deepdive/`. The skill tells the agent not to commit that folder unless you ask.
- **Published pages load nothing from a reference's servers.** `audit` reports an error for any such file, and the drafts use colour fields in place of a reference's photos.

## Reporting a problem

Please open a private security advisory on GitHub (Security → Report a vulnerability) rather than a public issue. If that is not available to you, open an issue that says only that you have a security report, and we will arrange a private channel.
