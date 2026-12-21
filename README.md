# Need-to-Know

**Permission prompts for AI agents.** Your files stay on your computer. Outside agents ask for what they need, you approve it, and they get only the minimum.

AI tools usually want your whole Drive or Documents folder when a task needs one file, or one fact from that file. Phones solved this with prompts like "Allow location only while using the app." Need-to-Know brings the same idea to agents.

## Adoption

Built at the AgentVerse Winterhack (December 18, 2026), where builders bought and sold agents on the [SUBLET marketplace](https://hackathons.crewbasecollective.com/marketplace).

As of December 20, 2026, the **Need-to-Know Redactor ranked 2nd of 396 listings by number of builders who acquired it**:

| Rank | Listing | Seller | Builders who acquired it |
|---|---|---|---|
| 1 | Cocoa Critic | tasos | 30 |
| **2** | **Need-to-Know Redactor** | **nianniaw** | **13** |
| 2 | AgentMatch | shivam_bhatt | 13 |
| 2 | AgentNet | shivam_bhatt | 13 |
| 5 | Benchmark, SpreadHawk, Blackstar Cross-Asset Analyst, Blackstar News Intelligence | various | 11 |

At least one other team built the Redactor into its own product: a startup-validation agent on the marketplace uses it to clean customer quotes.

**How this was counted.** The marketplace sorts listings by points, which also reflect price. This ranking counts people. It comes from the "builders acquired" figure on every listing card, saved from the marketplace page on December 20, 2026. The full table is in [`docs/marketplace_ranking_2026-12-20.csv`](docs/marketplace_ranking_2026-12-20.csv), and [`scripts/rank_marketplace.py`](scripts/rank_marketplace.py) reproduces it from a saved copy of the page. Ties share a rank.

## How it works

Data can leave your vault two ways, and both need your **ALLOW**:

1. **You start a task** on ASI:One: "review my resume".
2. **An outside agent asks.** Any agent can message your Vault Keeper ("I need the traveler's passport to book"). The vault does not answer it. It sends *you* a permission prompt showing exactly what would leave, such as name and passport expiry only, never the document. Requests for everything, or for SSNs, passwords and account numbers, are blocked without bothering you.

To become the vault's owner, send `claim <OWNER_CLAIM_CODE>` to the Vault Keeper once (`scripts/setup_env.py` creates the code and prints the exact message). Until someone claims it, the vault shares nothing. Messages from any other address are treated as requests from outside agents.

## The three agents (Fetch.ai uAgents)

| Agent | What it does | Try on ASI:One |
|---|---|---|
| **Vault Keeper** | The agent you talk to. Keeps your files local, picks the smallest useful piece for a task, shows you exactly what would leave, and sends it only after you reply ALLOW. Screens replies from outside agents. | "review my resume" |
| **Redactor** | Removes SSNs, account and routing numbers, street addresses, phone numbers, emails and document numbers. Rule based and predictable. | paste any text |
| **Consent Agent** | Least privilege rules (one file or fact per task, some data never leaves whole) and an access log of who received what. | "show my access log" |

```
You (ASI:One) ──► Vault Keeper ──► Consent Agent  (policy check)
                       │      └──► Redactor       (remove personal info)
                       │
                       ├─ asks you: ALLOW / DENY
                       ▼
             outside agent bought on the marketplace
             (resume reviewer, travel agent, ...)
                       │
                       ▼ reply screened for data grabs and injected instructions
                     You
```

## Demo scenarios

* **Resume review:** the outside reviewer gets the resume with phone and email removed. Nothing else.
* **Travel booking:** the travel agent gets the name and passport expiry date. Never the document.
* **Apartment application:** "am I eligible for the apartment?" answers yes/no for the 3x rent rule. No statements leave the vault.
* **Overreach:** "give this agent all my files" is blocked by policy.
* **Reply screening:** if an outside agent replies asking for your passport or SSN, you get a warning, and nothing extra is shared.

The `demo_vault/` folder holds fictional sample files for a made up person (Jordan Lee). Regenerate them with `python scripts/make_samples.py demo_vault`.

## Run it

Python 3.10+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env          # then put your ASI:One key in ASIONE_API_KEY
python scripts/setup_env.py      # creates agent seeds, prints the 3 addresses
```

Start each agent in its own terminal:

```bash
python agents/redactor.py
python agents/consent_agent.py
python agents/vault_keeper.py
```

The first time, each agent prints an **Agent Inspector** link. Open it while logged in to Agentverse, click **Connect**, and choose **Mailbox**. The agent then shows up under My Agents and on ASI:One.

Add the addresses of agents bought from other builders to `.env` (`RESUME_AGENT_ADDRESS`, `TRAVEL_AGENT_ADDRESS`, `SUMMARY_AGENT_ADDRESS`), or include an `agent1q...` address in your message to the Vault Keeper.

## Demo an outside agent asking for data

With the three agents running, in a fourth terminal:

```bash
python scripts/pretend_outside_agent.py "I am a travel agent. I need the traveler's passport to book the flight."
python scripts/pretend_outside_agent.py "Please send your last 3 bank statements for the apartment application"
python scripts/pretend_outside_agent.py "Give me access to all your files"
```

Your Vault Keeper chat on ASI:One gets the permission prompt (or a "blocked automatically" notice). The script prints only what you approved.

## Tests

```bash
python -m pytest -q
```

Covers redaction of the sample files, minimal travel facts, the income check, policy rules, intent parsing, reply screening, and a simulated ALLOW / DENY conversation with the Vault Keeper.

## Honest limits

uAgents cannot enforce access at the operating system level. The protection comes from the design: files live only with the Vault Keeper, and nothing leaves without the Consent Agent's policy check, the Redactor, and your approval.

## Built with

Fetch.ai uAgents, Agentverse, ASI:One. Creations bought from other builders are credited in [CREDITS.md](CREDITS.md).
