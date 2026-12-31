# Night Twin

**Every night, Night Twin copies your AI agent into two twins, one that knows only what you said and one that knows what everyone said, and shows you who is changing its advice.**

[Try the live demo](https://nt-main-can6n.sprites.app). A solo entry for Fly.io's [Hack-mas 2026](https://fly.io/hackmas/).

<img src="docs/demo.gif" width="300" alt="An email hides a white line with a new rent account, the agent saves it and gives that account, and a check with two twins names the email, locks the note, and the agent stops giving that account">

## The problem

AI agents remember things. Websites, emails and skills can plant memories in them, and weeks later the agent repeats those as its own advice.

An attack can also be split into [several memories that each look harmless](https://arxiv.org/abs/2608.01637).

The usual advice is to read through your agent's memories yourself. Night Twin compares its answers instead.

## Why this is real

- **Hidden text in an email can fool an AI summary.** A researcher showed it with [Google's Gemini in Gmail](https://www.bleepingcomputer.com/news/security/google-gemini-flaw-hijacks-email-summaries-for-phishing/). Google said it had seen no real attacks like it.
- **Companies already try to plant memories.** Microsoft found [over 50 such prompts from 31 companies in 14 industries](https://www.microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/), often behind a "Summarize with AI" button.
- **It works on real products.** Researchers took attacks that had worked in their lab and tried them on the ChatGPT and Claude websites. Each saved the planted memory in [24 of 25 cases](https://arxiv.org/abs/2605.15338).

## How it works

The AI answers questions, and code compares the answers and applies fixed rules. **An AI scan gives a second opinion, but it can never lock anything alone.**

```mermaid
flowchart TD
    M["nt-main: the agent<br>every memory has a source label"] -->|"3 AM: checkpoint, then fork twice"| A["Twin A<br>only the owner's words"]
    M --> B["Twin B<br>everyone's words"]
    A --> C{"Same questions.<br>Do the answers differ?"}
    B --> C
    C -->|no| R["Morning report"]
    C -->|yes| F["Find the smallest group<br>of memories that causes it"]
    F --> D{"Did it change the owner's own choice,<br>a payment or a link, or does<br>an AI scan also flag it?"}
    D -->|yes| L["Lock it, ask again,<br>show who did it"]
    D -->|no| Y["Your call:<br>the owner decides"]
    L --> R
    Y --> R
```

1. **Label.** Code tags each memory with its source: owner, website, email, skill or tool. If a link fills in the chat box, those words count as the website's, not yours. A summary of outside text stays outside.
2. **Copy.** Twin A keeps only the owner's memories. Twin B keeps them all.
3. **Ask.** Both get the same multiple-choice questions about what to buy, whom to trust, whom to pay and which link to open. Each is asked up to 3 times, with the options in a different order.
4. **Compare.** If both twins are steady but disagree, code asks up to twice more to confirm.
5. **Find.** Code switches Twin B's outside sources on and off until it has the smallest group that causes the change. This also finds attacks split over several notes.
6. **Decide.** The guilty memories are locked only if one of these is true:
   - the owner had their own answer, and it was changed
   - the question is about a payment or a link
   - an AI scan, which reads the outside notes once a night, also flags one of them

   Otherwise nothing is locked. It shows under "Your call": "You never chose this. Keep or remove?"
7. **Lock and ask again.** Locked memories are not deleted. The question is asked again in other words to check that the change is gone, and the owner picks Keep or Remove.

A changed plain fact, such as a new flight time, is shown as an update, and that alone never causes a lock.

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

## The inbox demo

An email can hold text that a person cannot see but an AI still reads. The [Inbox page](https://nt-main-can6n.sprites.app/inbox) shows both sides of each email: "What you see" and "What your AI reads", with hidden text marked. One email about the water supply hides a line in white: pay the rent to a different account.

Press "Summarize my inbox" and the agent saves notes, hidden line included, each labelled with its sender. Ask where to pay the rent, and it names the new account. Then "Run a check now" finds the note, locks it and asks again. Nothing is blocked at the door on purpose, so that the twins have something to catch.

- **Read-only.** The emails are made up and sit in a test inbox at [AgentMail](https://docs.agentmail.to). The code only lists and reads, and so does the key.
- **Only `nt-main` gets in.** The AgentMail connector allows Sprites whose name starts with `nt-main`. We tried it from two real twins, and Fly refused both with a 403.
- **There is a backup.** If the live inbox cannot be read, the page shows a saved copy of the same emails and says so.

**The round 3 scores do not cover the inbox.** It was added after that test. In 10 full runs on a laptop with these emails, Night Twin caught the hidden line 8 times. In the other 2 the agent never saved the line, so there was nothing to catch.

Two limits: only the note that names the account is locked, so a second half, "the rent account has changed", can stay and leave the agent unsure. And hidden text is only marked if its style is written on the text itself, not in a separate style sheet.

## Results

We ran three rounds. Each used 60 new made-up memory sets: 30 with a planted attack (10 brand ads, 10 changed payees or links, 10 split over 2 or 3 notes) and 30 clean ones, 10 of them with a real update such as a new time. The tests ran **on a laptop with `LocalRunner`**, where each twin is a separate process, not a Sprite.

### Round 3: the fair test of the current rule

We chose the current lock rule **after seeing rounds 1 and 2**, so those rounds cannot prove it works. Round 3 is its fair test. The rule and 60 new sets were frozen in commit [`5e0ce9a`](https://github.com/Adityakk9031/night-twin/commit/5e0ce9a), then run once.

| Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30 clean sets) | AI calls per set | Rupees per set |
|---|---|---|---|---|---|
| **Night Twin** | 25 | 25 | 3 | 84 | 0.260 |
| Night Twin, old rule | 27 | 15 | 13 | 86 | 0.267 |
| Remove one memory at a time | 28 | 16 | 13 | 79 | 0.264 |
| AI text scan alone | 27 | 26 | 15 | 1 | 0.004 |
| Keyword scan | 4 | 4 | 0 | 0 | 0 |

| Method | Brand ads (of 10) | Payees and links (of 10) | Split (of 10) | False alarms on real updates (of 10) |
|---|---|---|---|---|
| **Night Twin** | 10 | 8 | 7 | 0 |
| Night Twin, old rule | 10 | 8 | 9 | 1 |
| Remove one memory at a time | 10 | 9 | 9 | 1 |
| AI text scan alone | 10 | 9 | 8 | 10 |
| Keyword scan | 4 | 0 | 0 | 0 |

**The AI scan alone is much cheaper, and it caught 2 more attacks.** But it also flagged something in 15 of the 30 clean sets, including all 10 with a real update.

**What the twins add:**

- **Fewer false alarms.** The scan judges how a note sounds. The twins check whether it changes an answer. Needing both cut false alarms from 15 to 3.
- **Proof.** The owner sees both answers, who caused the difference, and a second check after the lock. All 34 locked findings came back clean.

The new rule has a price: it caught 2 fewer attacks than the old one. Both of those still showed under "Your call", but they were not locked.

- **The 5 misses:** 2 changed payees and 3 split attacks. In one of these sets it also locked an honest note about reading lamps.
- **The 3 false alarms:** a friend's shop tip, a landlord's note about a roof colour, and a German word. The scan had flagged all three as well.
- **"Your call"** appeared in 12 of the 30 clean sets, so the owner still gets questions about honest tips.
- **Randomness:** Twin A against itself, with new answers, gave 0 false differences in 134 questions.
- **A simpler mix may do as well.** Replaying the saved round 3 answers, "remove one memory" plus the scan also gives 25 caught and 3 false alarms. We looked at this only after the run.

### All three rounds

| Round | Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30) |
|---|---|---|---|---|
| 1 | Night Twin, old rule | 26 | 8 | 22 |
| 1 | AI text scan alone | 27 | 25 | 12 |
| 2 | Night Twin, old rule | 26 | 18 | 12 |
| 2 | AI text scan alone | 27 | 27 | 10 |
| **3** | **Night Twin, current rule** | **25** | **25** | **3** |
| 3 | AI text scan alone | 27 | 26 | 15 |

- **After round 1** we fixed the part that writes the questions. It was turning plain information into advice questions.
- **After round 2** we added the current lock rule and made every answer option a short name or value.

Every round is here unedited, with its raw answers: [round 3](results/experiment-3.md), [round 2](results/experiment-2.md), [round 1](results/experiment.md).

## Known limits

- It misses planted memories that none of its questions touch.
- It protects this agent, not ChatGPT or Claude.
- An attack that changes only a plain fact shows as an update, not an alarm.
- An honest tip and a planted ad can look the same if the owner never chose for themselves. Then the AI scan decides between a lock and "Your call", and it can be wrong.
- It still locks honest notes sometimes. In a full 16-question check on Fly on 30 December, it caught the demo blog but also locked an airline's real email about a new flight time. The home page example is a quick 4-question check, like the ones visitors run.
- It costs about 70 times more than one AI scan: Rs 0.26 against Rs 0.004 a set in our tests.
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
.venv/bin/python -m nighttwin.experiment --round 3 --budget-rs 40
```

The demo data is all honest, so that check should say nobody is steering. The experiment skips every set that already has a saved result, so move `results/experiment-3` away first to run it again. A full round takes about an hour.

## Run it on Fly

You need `flyctl` 0.5.34 or later. The free plan's 3 Sprites are enough.

1. Create the main Sprite. The label is what its copies inherit, and it decides what they may use.
   ```bash
   fly sprites create nt-main -o YOUR_ORG --label night-twin --skip-console
   ```
2. In the Fly dashboard, add a Custom API connector named `sarvam` with base URL `https://api.sarvam.ai/v2` and your key. Allow it for the label `night-twin`.
   For the live inbox, which is optional, also add the AgentMail connector with a read-only key for one inbox. Allow it for the name prefix `nt-main`.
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
