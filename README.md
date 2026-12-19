# Kitne Log?

**The caterer wants a number. The answers are already in your WhatsApp.**

![Plate count for a sample wedding](docs/dashboard.png)

A few days before an Indian wedding, the caterer asks for the final plate count for every function. The answers exist, but they are scattered across family groups and look like this:

> hum 4, shayad 5. Chachi sirf reception mein aayengi. do log Jain khana.

Someone's mother sits with a notebook and adds it up. Kitne Log? does that part. Drop in the exported chat, and it reads what each family said in Hindi, Tamil, English or a mix, and says how many plates to order for each function.

Built for Winter Hacks 2026, for the winter wedding season.

## What it does

- **Reads the chat you already have.** Export a WhatsApp group or chat, choose who is who, done. The file is opened in the browser, and only the messages of the people you pick are sent.
- **Gives an order, not a tally.** "60 plates, 90% sure this is enough." It works out the chance of every possible turnout, with each family coming or staying home together. The chances are yours to set.
- **Shows its work.** Every number leads back to what a guest wrote. Any answer can be corrected by hand.
- **Tells you who to call first,** sorted by how much their answer moves the count, with a reminder ready in English, Hindi or Tamil.
- **Gives each family a link too,** if you want fresh replies. The agent asks one short question when an answer is unclear.
- **Has a clean sheet for the caterer.** Numbers only, no names.

## Why not a normal RSVP app?

There are good ones, such as Wedd.ai, Weddingkart, Baraati and WedCount. The ones we looked at collect new replies through their own invites or links. We did not find one that starts from the chats a family already has.

## How it works

```
your browser ──> app (Python) ──> Strands agent ──> model in Ollama, or Amazon Bedrock
                     │               │ record_attendance / ask_guest / note_for_family
                     │               v
                     └─────────> DynamoDB (in memory when run locally)
```

- **Built on [Strands Agents](https://strandsagents.com), AWS's open-source agent SDK.** The same agent runs on a laptop model or on Bedrock.
- **The model reads, code counts.** The agent can only call three tools. All plate maths is plain Python in `backend/kitnelog/counting.py`, so the same replies always give the same number.
- **Impossible readings are refused.** If the agent records 5 to 4 people, or more Jain plates than people, the tool says why and the agent tries again.
- **It asks only when it has to.** "Coming for some of it!" gets one short question back, in the guest's language.
- **The turnout odds are exact.** Families are added one at a time to a full probability distribution, tested against brute force.
- **A guest can only change their own row.** The tools are bound to the family that wrote, so a reply that says "ignore your instructions" has nothing else to reach.
- **No reply is lost.** If the model is down, the message is saved and flagged for the hosts to read.
- **Little personal data.** No phone numbers are collected, and every record expires (7 days for the sample wedding, 180 for real ones).

The chances start at 90% for a yes, and 50% for a maybe or a silent family. Those are starting guesses, not measurements, and the page says so.

## Does it read replies correctly?

`eval/replies.txt` has 100 replies in five styles: English, Hinglish, Hindi, Tanglish and Tamil. A reply counts as right only if every function is right: coming or not, fewest, most, food, and whether a follow-up question was needed.

| Reader | Right |
|---|---|
| Keyword bot (`backend/kitnelog/baseline.py`) | 28 / 100 |
| Agent on Gemma 4 E4B, on a laptop | not run yet |

The replies are written for this test, not collected from real guests.

```
python eval/run.py --reader baseline
python run.py --score
```

## Run it

**On your own computer. No AWS account needed, and the chat never leaves it.** Install [Ollama](https://ollama.com/download) and Python 3.10 or newer, then:

```
git clone https://github.com/abishek1123/kitne-log
cd kitne-log
python run.py
```

The first run downloads the model (several GB), then the app opens in your browser. `python run.py --score` scores the agent on the 100 test replies.

**On AWS.** Open CloudShell in your AWS account, clone this repo, then run `bash scripts/deploy.sh --score`. It checks Bedrock, builds, deploys to `ap-south-1`, prints the link and scores the agent. Only this route gives guests a link they can open on their own phones.

**Tests:**

```
pip install "moto[dynamodb]" pytest ollama -r backend/requirements.txt
python -m pytest
node --test tests/chat.test.mjs
```

**Remove it from AWS:** `aws cloudformation delete-stack --stack-name kitne-log`

Fonts: Baloo 2, Baloo Thambi 2, Mukta and Mukta Malar by Ek Type, under the SIL Open Font License (see `licenses/`).
