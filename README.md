# xenofex7.github.io

Root of the GitHub Pages sites under xenofex7.github.io. Holds the Google Search Console verification for all project sites.

It also serves `robots.txt` for every project site under this host: crawlers read `robots.txt` only from the host root, so the sitemap of each project site is referenced here.

`index.html` lists the project sites. The GitHub stats in its hero are rewritten every Monday by the `Update stats` workflow (`scripts/update-stats.py`, between the `stats:start` and `stats:end` markers). The workflow needs a `STATS_TOKEN` secret: a personal access token that can read the contributions and languages of all own repositories, including private ones.
