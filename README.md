# Who writes the AI agent protocols?

A count of who commits to the specifications of two AI agent protocols, the Model Context Protocol (MCP) and Agent2Agent (A2A), grouped by the region of the contributor's employer and by the contributor's declared place of residence.

## Result

Commits between 29 December 2025 and 29 December 2026, excluding merge commits and bots.

By employer (the company stated on the contributor's public GitHub profile or, failing that, the commit email domain; region is where the parent company is headquartered):

| Specification | Commits | Accounts | United States | EU | Unclassified |
| --- | --- | --- | --- | --- | --- |
| MCP | 1,373 | 129 | 84.6% | 0.8% | 12.5% |
| A2A | 219 | 79 | 63.0% | 0.9% | 33.8% |

By residence (the location stated on the public profile):

| Specification | United States | EU | United Kingdom | No location stated |
| --- | --- | --- | --- | --- |
| MCP | 28.4% | 2.0% | 13.1% | 52.3% |
| A2A | 15.5% | 26.0% | 0% | 48.4% |

Cross-tabulation:

- In A2A, 14 accounts state an EU location and account for 57 commits. Of those, 49 are for US-headquartered employers and 8 have no classified employer.
- In MCP, accounts stating a UK location account for 180 commits, 148 of them for US-headquartered employers.

## Files

- `datos/mcp.csv`, `datos/a2a.csv`: one row per contributor account, with commit count, stated company, stated location and commit email domain. Names and email addresses are not included. Accounts with no linked profile appear as `sin-cuenta-N`.
- `mapa_regiones.csv`: the rules that map a company, an email domain or a location to a region. The first matching rule wins.
- `medir.py`: collects the data and prints the tables.

## Reproduce the tables

```bash
python medir.py resumen datos/mcp.csv datos/a2a.csv
```

## How the data were collected

The rows in `datos/` were collected on 29 December 2026 from a web browser, using GitHub's public commits API for the two specification repositories (`modelcontextprotocol/modelcontextprotocol` and `a2aproject/A2A`) and the public profile page of each contributor account.

`medir.py github` is meant to repeat that collection with a GitHub token, and `medir.py ietf` to do the same for IETF drafts. Neither of those two commands had been run end to end when this was published. `medir.py gitlog` and `medir.py resumen` have been tested.

## Limits

- About half of all commits come from accounts that state no location, including three of the most active MCP accounts.
- Company and location are voluntary profile fields and may be empty or out of date.
- The rows are accounts, not people. Some people commit from more than one account.
- A commit that fixes a typo counts the same as one that writes a section.
- The count shows who writes the text, not who decides what goes in it.
- A recount from the repository's git history gave an MCP total about 3% lower (1,330 commits).
- Regions are assigned by the rules in `mapa_regiones.csv`, which reflect one person's reading of where each company is headquartered.
