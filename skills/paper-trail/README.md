# paper-trail

Rules and three small scripts that keep AI family history research honest. Use it next to a genealogy skill that knows the archives.

I made it after running a bunch of other people's skills on my own family. My agents repeated searches, counted pages nobody had read, and almost added the wrong ancestor.

## What's inside

- `SKILL.md`: the rules, for the agent
- `scripts/log.py`: a shared log of searches and pages. It refuses "not found" until you show the search can find a name you know is there
- `scripts/blind.py`: copies pages under neutral names and without metadata, so another model can read them without hints
- `scripts/audit.py`: reads a GEDCOM and lists impossible dates and parent links with no shared citation, closest to you first

Python 3.10 or newer, nothing to install. Your family's data stays in your own folder.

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
- [Found](https://github.com/0xBreadguy/found) by @bread_: publishing a family site without exposing the family
- [The first skill I ran](https://gist.github.com/steveruizok/9741dbc3726334adbc037f7316aa1914), a gist by steveruizok

## License

MIT
