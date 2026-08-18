# Skills

## last30days

Vendored from [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill)
(v3.21.1, upstream commit `9243a32`), MIT licensed.

Researches what people are actually saying about a topic over the last 30 days,
pulling posts and engagement from Reddit, X, YouTube, TikTok, Hacker News,
Polymarket, GitHub and the web.

Because it lives in `.claude/skills/`, Claude Code picks it up automatically for
anyone working in this repository — no per-machine install needed.

### Usage

Ask Claude for `/last30days <topic>`, or run the script directly:

```
python3.12 .claude/skills/last30days/scripts/last30days.py "nvidia earnings reaction"
```

### Requirements

- Python 3.12+ (the script refuses to run on older versions)
- `node` for the vendored X search client

Free sources work with no configuration. Optional premium sources
(ScrapeCreators, Brave, Apify, X cookies, ...) read API keys from the
environment — see `SKILL.md` and the upstream `CONFIGURATION.md` for the list.

### Updating

Re-copy `skills/last30days/` from the upstream repository. The demo media in
upstream's `assets/` directory (~14 MB, unreferenced by the skill) is
deliberately not vendored here.
