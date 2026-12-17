# Kitne Log?

**Guests reply in their own words. Your caterer gets a number.**

Indian weddings have several functions, and families have to tell the caterer a plate count for each. Guests do not fill in forms. They reply like this:

> hum 4, shayad 5. Chachi sirf reception mein aayengi. do log Jain khana.

Kitne Log? gives every family a link. They answer in Hindi, Tamil, English or a mix. An agent works out who is coming to which function, how many, and what they eat. The hosts see one plate count per function, how far it could still move, and which families to call first.

Built for Winter Hacks 2026, for the winter wedding season.

## How it works

```
guest page ──> API Gateway ──> Lambda ──> Strands agent ──> Amazon Bedrock (Nova 2 Lite)
                                 │            │ record_attendance / ask_guest / note_for_family
family dashboard <───────────────┤            v
                                 └──────> DynamoDB
```

- **The model reads, code counts.** The agent can only call three tools. All plate maths is plain Python in `backend/kitnelog/counting.py`, so the same replies always give the same number.
- **Impossible readings are refused.** If the agent records 5 to 4 people, or more Jain plates than people, the tool says why and the agent tries again.
- **It asks only when it has to.** "Coming for some of it!" gets one short question back, in the guest's language.
- **A guest can only change their own row.** The tools are bound to the family that wrote, so a reply that says "ignore your instructions" has nothing else to reach.
- **No reply is lost.** If the model is down, the message is saved and flagged for the hosts to read.
- **Little personal data.** No phone numbers are collected, and every record expires (7 days for the sample wedding, 180 for real ones).

The big number on the dashboard counts firm answers in full and assumes half of the maybes and silent families turn up. That half is an assumption, not a measurement, and the page says so.

## Does it read replies correctly?

`eval/replies.txt` has 100 replies in five styles: English, Hinglish, Hindi, Tanglish and Tamil. A reply counts as right only if every function is right: coming or not, fewest, most, food, and whether a follow-up question was needed.

| Reader | Right |
|---|---|
| Keyword bot (`backend/kitnelog/baseline.py`) | 28 / 100 |
| Agent on Nova 2 Lite | not run yet |

The replies are written for this test, not collected from real guests.

```
python eval/run.py --reader baseline
python eval/run.py --reader bedrock --misses
```

## Run it

**On AWS.** Open CloudShell in your AWS account, clone this repo, then:

```
bash scripts/deploy.sh --score
```

It checks Bedrock, builds, deploys to `ap-south-1`, prints the link and scores the agent.

**On your machine, no AWS needed.** This uses the keyword bot instead of the agent, so it will misread messy replies.

```
pip install "moto[dynamodb]" pytest -r backend/requirements.txt
python scripts/local.py
python -m pytest
```

**Remove it:** `aws cloudformation delete-stack --stack-name kitne-log`
