# Literature fixtures

| file | origin |
|---|---|
| `arxiv.xml` | real arXiv Atom response (query "dark channel prior", 2 results) |
| `openalex.json` | real OpenAlex `/works` response (authorships truncated) |
| `openreview.json` | real OpenReview API v2 `/notes/search` response |
| `dblp.json`, `s2.json`, `crossref.json` | hand-written in the documented response shape (those hosts were not reachable from the build sandbox) |
| `dblp_challenge.html` | shape of the anti-bot page DBLP may serve instead of JSON |
