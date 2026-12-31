# paper-trail

Start your family tree with an AI agent, and keep it honest. It interviews you first, then helps you search.

The quickest way is to send this to your agent:

> Read https://github.com/nachoiacovino/skills/tree/main/skills/paper-trail and interview me to start my family tree.

I made it after running a bunch of other people's skills on my own family. My agents repeated searches, counted pages nobody had read, and almost added the wrong ancestor.

If you're the agent: open [SKILL.md](SKILL.md) and [the interview](references/interview.md) now, then ask your first question. The scripts can wait until there's something to search.

## What's inside

- `SKILL.md`: where to start and the rules, for the agent
- `references/interview.md`: what to ask you and your relatives, a few questions at a time
- `references/familysearch.md`: how to find your way around FamilySearch
- `references/many-agents.md`: how to run several agents without annoying the websites
- `references/open-archives.md`: zero-Cloudflare Library of Congress channels, official free archive API keys, and common archive traps
- `references/scans.md`: non-destructive scan cleanup rules (zero generative AI on handwriting/text) and searchable PDF OCR
- `scripts/log.py`: a shared log of searches, read pages, ruled-out namesakes (`dead-end`), archive tips (`tactic`), and magic-byte/leak checks (`check`). It refuses "not found" until you show the search can find a name you know is there
- `scripts/uncertain.py`: word-level uncertain-handwriting queue with cropped word + line HTML review sheets for a person to check
- `scripts/blind.py`: copies pages under neutral names and without metadata, so another model can read them without hints
- `scripts/turns.py`: one agent at a time per website, hard-lock for human-only sites, and everybody stops when a site says no
- `scripts/loc.py` & `scripts/archive_apis.py`: zero-dependency clients for zero-Cloudflare Library of Congress channels, DPLA, NARA v2, GovInfo, NYPL, and Europeana (honouring `turns.py` locks)
- `scripts/ocr_pdfs.py`: adds an invisible searchable text layer to printed PDFs via local `ocrmypdf` without changing pixels
- `scripts/audit.py`: reads a GEDCOM and lists impossible dates and parent links with no shared citation, closest to you first

Python 3.10 or newer, nothing else to install. `turns.py` needs macOS or Linux. Your family's data stays in your own folder.

## Install

    git clone https://github.com/nachoiacovino/skills
    cp -R skills/skills/paper-trail ~/.claude/skills/

Codex and other agents often use `~/.agents/skills/` instead. Then ask your agent to use paper-trail when it works on your tree.

From the `paper-trail` folder, try the audit on an invented family:

    python3 scripts/audit.py examples/invented.ged --root @I1@

Run the tests with `python3 tests/test_scripts.py`.

## Where the ideas come from

The text and code here are my own, but these people had many of the ideas first. Go use their work:

- [genealogy-harness](https://github.com/grod220/genealogy-harness) by @grod220: a second agent that checks without knowing the answer
- [genealogy-toolkit](https://github.com/Tracery-Genealogy/genealogy-toolkit) by Tracery: "not found" needs a control
- [Before You Share That Family Tree Your AI Agent Made](https://x.com/denyse__allen/status/2136108133411860979) by @denyse__allen: auditing what the agents did
- [genealogy-research](https://github.com/sliday/genealogy-research) by @staskulesh: proof levels and handwriting
- [genealogy-agent-skills](https://github.com/ItIsCuthNotCup/genealogy-agent-skills) by @ItsCuthulhu: Italian archives, surnames and open archive APIs
- [genealogy-research-skill](https://github.com/anihakutin/genealogy-research-skill) shared by @heshie: Jewish family history
- [autoresearch-genealogy](https://github.com/mattprusak/autoresearch-genealogy) by mattprusak: archive guides
- [agentic-genealogy](https://github.com/kravtsovd/agentic-genealogy) by @DanielKravtsov: knowing what a paid search will answer before you pay
- [Found](https://github.com/0xBreadguy/found) by @bread_: publishing a family site without exposing the family
- [Ethical Genealogy Agent Kit](https://github.com/starl3xx/ethical-genealogy-agent-kit) by @starl3xx: word-level handwriting verification sheets, zero-Cloudflare Library of Congress & official archive API clients, and non-destructive scan/OCR workflows
- [The first skill I ran](https://gist.github.com/steveruizok/9741dbc3726334adbc037f7316aa1914), a gist by steveruizok

## License

MIT
