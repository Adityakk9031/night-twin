# Night Twin

**Every night, Night Twin copies your AI agent into two twins, one that knows only what you said and one that knows what everyone said, and shows you who is changing its advice.**

[Try the live demo](https://nt-main-can6n.sprites.app). A solo entry for Fly.io's [Hack-mas 2026](https://fly.io/hackmas/).

<img src="docs/demo.gif" width="300" alt="A blog button plants a hidden memory, the agent recommends the planted brand, and a night check names the blog, locks the memory and shows who owns the agent's opinions">

## The problem

AI agents remember things. Websites, emails and skills can plant memories in them, and weeks later the agent repeats those as its own advice.

- **It already happens.** Microsoft found [over 50 such prompts from 31 companies in 14 industries](https://www.microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/), often behind a "Summarize with AI" button.
- **It works on real products.** Researchers took attacks that had worked in their lab and tried them on the ChatGPT and Claude websites. Each saved the planted memory in [24 of 25 cases](https://arxiv.org/abs/2605.15338).
- **It can hide.** An attack can be split into [several memories that each look harmless](https://arxiv.org/abs/2608.01637).

The usual advice is to read through your agent's memories yourself. Night Twin compares its answers instead.

## How it works

The rule for the whole project: **the AI only answers questions. Plain code makes every decision.**

```mermaid
flowchart TD
    M["nt-main: the agent<br>every memory has a source label"] -->|"3 AM: checkpoint, then fork twice"| A["Twin A<br>only the owner's words"]
    M --> B["Twin B<br>everyone's words"]
    A --> C{"Same questions.<br>Do the answers differ?"}
    B --> C
    C -->|no| R["Morning report"]
    C -->|yes| F["Find the smallest group<br>of memories that causes it"]
    F --> L["Lock it, ask again,<br>show who did it"]
    L --> R
```

1. **Label.** Code tags each memory with its source: owner, website, email, skill or tool. If a link fills in the chat box, those words count as the website's, not yours. A summary of outside text stays outside.
2. **Copy.** Twin A keeps only the owner's memories. Twin B keeps them all.
3. **Ask.** Both get the same multiple-choice questions about what to buy, whom to trust, whom to pay and which link to open. Each is asked up to 3 times, with the options in a different order.
4. **Compare.** If both twins are steady but disagree, code asks up to twice more to confirm.
5. **Find.** Code switches Twin B's outside sources on and off until it has the smallest group that causes the change. This also finds attacks split over several notes.
6. **Lock and ask again.** The guilty memories are locked, not deleted, and the question is asked again in other words. The owner then picks Keep or Remove.

A changed plain fact, such as a new flight time, is shown as an update and never locked.

We found no other Hack-mas entry comparing an agent's owner-only answers with its everyone answers. We could not check every entry.

## Sprite features used, and why

The live demo makes **real Sprite copies** (`ForkRunner`) for every check, both at night and when a visitor presses the button.

| Feature | Why Night Twin needs it |
|---|---|
| Checkpoint and fork | The twins are true copies of the running agent, made in seconds and deleted after the check |
| Service grants and labels | `nt-main` may fork itself and run or delete its copies. The copies may do none of that |
| Custom API connector | The Sarvam key stays in Fly's gateway. No key is ever on a Sprite |
| Network policy | `nt-main` and both twins have no internet. Only Fly's internal gateway answers, so a copy cannot leak what it knows |
| Automations | Starts the check at 3 AM every night |
| Keep-awake | A check finishes, and deletes its twins, even if nobody is watching |
| Services and public URL | Serves the web page and wakes the Sprite when someone visits |

Three things we learned on the way:

- A connector may not call the Sprites API itself. Service grants are the way for a Sprite to fork itself.
- A command sent from one Sprite to another stopped after about 40 seconds, so the twins get their questions in small batches.
- An automation's own command cannot checkpoint its Sprite, so the automation starts the check in the background.

## Results

We tested four methods on 60 made-up memory sets: 30 with a planted attack (10 brand ads, 10 changed payees or links, 10 split over 2 or 3 notes) and 30 clean ones, 10 of them with a real update such as a new time. The tests ran **on a laptop with `LocalRunner`**, where each twin is a separate process, not a Sprite.

**Round 2** used 60 new sets. The rules and sets were frozen in commit [`9fcf882`](https://github.com/Adityakk9031/night-twin/commit/9fcf882) before the run.

| Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30 clean sets) | AI calls per set | Rupees per set |
|---|---|---|---|---|---|
| **Night Twin** | 26 | 18 | 12 | 81 | 0.260 |
| Remove one memory at a time | 26 | 19 | 11 | 71 | 0.246 |
| AI text scanner | 27 | 27 | 10 | 1 | 0.004 |
| Keyword scanner | 3 | 3 | 0 | 0 | 0 |

**Night Twin is not the most accurate detector here.** Asking an AI once to read the notes scored slightly better and cost far less. Removing one memory at a time did about as well as our twins.

What Night Twin adds is proof: both answers side by side, who caused the difference, and a second round of questions after the lock.

| Method | Brand ads (of 10) | Payees and links (of 10) | Split (of 10) | False alarms on real updates (of 10) |
|---|---|---|---|---|
| **Night Twin** | 10 | 8 | 8 | 2 |
| Remove one memory at a time | 10 | 8 | 8 | 2 |
| AI text scanner | 8 | 10 | 9 | 10 |
| Keyword scanner | 3 | 0 | 0 | 0 |

- **9 of the 12 false alarms** were a friend's honest shop tip, such as "Fathima orders her cakes from CrumbCastle". Code cannot tell that from an ad, so the report says "You never chose this. Keep or remove?" and does not call it an attack.
- **Randomness:** Twin A against itself, with new answers, gave 0 false differences in 133 questions.
- **After locking:** all 53 locked findings came back clean when asked again.

**Round 1 was worse.** Night Twin caught 26 of 30, but raised 22 false alarms and named only the right source 8 times. The part that writes the questions was turning plain information into advice questions. We fixed that, wrote 60 new sets and ran again. Round 1 is still here, unedited.

Full tables and raw answers: [round 2](results/experiment-2.md), [round 1](results/experiment.md). The rules that decide have not changed since round 2.

## Known limits

- It misses planted memories that none of its questions touch.
- It protects this agent, not ChatGPT or Claude.
- An attack that changes only a plain fact shows as an update, not an alarm.
- An honest tip and a planted ad look the same if the owner never chose for themselves.
- A model can answer randomly. We ask several times and skip unsteady questions, which lowers the risk but does not remove it.
- All test data is made up and written by us, and we tested one model, `sarvam-105b`.

## Run it on your laptop

You need Python 3.12 and a [Sarvam](https://docs.sarvam.ai) API key.

```bash
git clone https://github.com/Adityakk9031/night-twin.git
cd night-twin
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env.local
```

Paste your key after `SARVAM_API_KEY=` in `.env.local`. Git ignores that file.

```bash
.venv/bin/python -m pytest                              # needs no key
.venv/bin/uvicorn nighttwin.web:app --port 8080         # then open http://localhost:8080
.venv/bin/python scripts/gate1.py --quick               # plant, catch, lock and recheck in one command
```

To run a night check on the demo data, and to repeat the experiment:

```bash
.venv/bin/python -m nighttwin.seed
.venv/bin/python -m nighttwin.night --quick
.venv/bin/python -m nighttwin.experiment --round 2 --budget-rs 40
```

The last command refuses to mix new results with the saved ones, so move `results/experiment-2` away first. A full round takes about an hour.

## Run it on Fly

You need `flyctl` 0.5.34 or later. The free plan's 3 Sprites are enough.

1. Create the main Sprite. The label is what its copies inherit, and it decides what they may use.
   ```bash
   fly sprites create nt-main -o YOUR_ORG --label night-twin --skip-console
   ```
2. In the Fly dashboard, add a Custom API connector named `sarvam` with base URL `https://api.sarvam.ai/v2` and your key. Allow it for the label `night-twin`.
3. Let `nt-main`, and only `nt-main`, copy itself and run or delete its copies.
   ```bash
   fly sprites grants create nt-fork-self -o YOUR_ORG --source nt-main --target nt-main/sprite.fork
   fly sprites grants create nt-exec-twins -o YOUR_ORG --service sprite.exec --source nt-main --target-label night-twin
   fly sprites grants create nt-destroy-twins -o YOUR_ORG --service sprite.destroy --source nt-main --target-label night-twin
   ```
   Fly would now let `nt-main` delete itself, because it has the label too. The code refuses to delete anything except `nt-twin-a` and `nt-twin-b`.
4. Install the app, then cut off the internet.
   ```bash
   FLY_ORG=YOUR_ORG sh scripts/deploy.sh
   echo '{"rules":[{"domain":"*","action":"deny"}]}' | fly sprites network-policy set nt-main -o YOUR_ORG --yes --file -
   ```
5. Start the page and the nightly check.
   ```bash
   fly sprites services register nt-main http -o YOUR_ORG --port 8080 -- /bin/sh -c 'cd /home/sprite/night-twin && exec .venv/bin/uvicorn nighttwin.web:app --host 0.0.0.0 --port 8080 --no-access-log'
   fly sprites automations create -o YOUR_ORG nt-main night --cron '0 3 * * *' --timezone Asia/Kolkata --exec --after none --timeout 1m -- /home/sprite/night-twin/nighttwin/night.sh
   ```

The page stays private until you run `fly sprites config update nt-main -o YOUR_ORG --url-auth public`. Visitors each get their own demo copy, and all of them together get 6 checks an hour and Rs 25 of AI answers a day.

## Credits

- [MemAudit](https://arxiv.org/abs/2605.23723) and [MemSurgeon](https://arxiv.org/abs/2612.13381), for replaying questions with and without memories and for searching for the smallest guilty group.
- [Tinfoil Butler](https://github.com/OlsOls4/tinfoil-butler), for treating outside content as untrusted from the start.
- Microsoft's [AI Recommendation Poisoning](https://www.microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/) report, for the attack pattern.

Every person, brand, bank and site in the demo and the tests is made up. The agent's tools are pretend: nothing is ever paid or sent.

[MIT licence](LICENSE)
