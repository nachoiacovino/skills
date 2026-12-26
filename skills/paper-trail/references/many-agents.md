# Many agents at once

More agents help with reading. They don't help with one website, which only sees one visitor asking too much. We opened more tabs, and two sites refused us the same day.

## Split the work, not the site

- Give each agent a different question, town or book, so nobody reads the same page twice.
- Different websites can run at the same time. The same website gets one agent at a time.
- Download a page once and share the file. Ten agents can read saved pages without touching the site.
- Agents write their own notes. One lead checks them and edits the tree.
- Give the cheap reading to a smaller model and the doubtful pages to a better one.

## Browsers

- With a browser tool that has sessions, give each agent its own, so they don't steal each other's tab: `agent-browser --session <agent name> open <url>`.
- Never let agents loose in the person's everyday browser. If a site needs their login, use one window they know about, with one agent.
- Close sessions when you finish. Forgotten browsers eat the computer's memory.

## Taking turns

`turns.py` lets one agent at a time use a site and leaves a pause between visits. Every agent must run it from the same family folder.

    python3 <skill>/scripts/turns.py run archive.example --gap 5 -- <your command>

If the site answers 403, 429, a captcha or "unusual traffic", say so right away:

    python3 <skill>/scripts/turns.py refused archive.example --why "429"

That closes the site for everybody for 20 minutes. A second refusal closes it until the person looks at it and runs `clear`. Use the time on saved pages or another source.

Don't switch browser, account, address or identity to keep going. A site that says no is asking for a different way in: its own download, an API key, an email to the archive, or a person at the keyboard.

Check the site's terms and robots.txt before automating anything. If they say no, hand that site to the person. Turns make you polite, they don't give you permission.
