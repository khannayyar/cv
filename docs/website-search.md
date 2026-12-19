# Free website search

The homepage uses browser-only search. It requires no API key, subscription or
backend. Results are excerpts and links to existing website pages.

`js/search.js` loads the public `data/search-index.json` file when a visitor
searches. `js/profile-search.js` ranks matching entries with topic synonyms.
Queries remain in the browser. A failed index load can be retried by searching
again.

After changing CV data or page content, rebuild the index manually:

```sh
python3 scripts/build_search_index.py
```

Commit the updated source files and search index, then push them to GitHub. The
website is served from the repository root using branch-based Pages publishing,
as described in `README.md`. There are no custom GitHub Actions workflows.

For an optional standalone public-site package, `python3 scripts/build_site.py`
also rebuilds the index and creates `dist/`. This generated directory is not
needed for normal repository-root publishing.
