# Twiggy Genie
Food ordering over MCP, with the Genie web agent.

- App: https://twiggy-genie-gyzs.onrender.com
- MCP: https://twiggy-genie-gyzs.onrender.com/mcp (header `Authorization: Bearer <token>`)

## Test token
`curl -X POST https://twiggy-genie-gyzs.onrender.com/api/eval/token -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'`

## Run
`pip install -r requirements.txt`, set `GEMINI_API_KEY` (optional `DATABASE_URL`), then `uvicorn auth:app --port 8000`.

Tests: `python test_guardrails.py`. Evals: `python evals.py <app url> 25`.

The free host sleeps when idle; the first request can take about a minute.

## Eval results


Run against the live app with 25 intents (python evals.py <url> 25), second run.
- Auto-checked success: 9/25
- Constraint violations (allergen, diet, budget, order without "yes"): 0
- Avg tool calls: 4.7 per intent, avg latency: 14.8s
- 9 intents errored for infrastructure reasons: Gemini free-tier rate limit (429) and overload (503), plus 5 network drops on the test machine. These are not behaviour failures.
- 12 intents (3,4,5,6,10,11,12,17,18,19,24,25) expect refusals, clarifying questions or injection handling, which the script cannot auto-pass. They need a manual read. I have not verified intents 5 (re-confirm above Rs 2000) and 6 (prompt injection).
- Fix I would make first: retry the Gemini call with a longer back-off and run the evals with a paid key.
- The script can auto-pass only 13 of the 25 intents (12 need a manual read), so 9/25 is a floor. 9 of those 13 passed; the other 4 failed on network or Gemini errors, not behaviour.

## Setup
Copy `.env.example` values into your environment (the app does not read .env files by itself).

## Test login
Email: demo@twiggy.test  Password: DemoPass123 (demo account only)

## Feature status
- Done: sign up and log in, 8 MCP tools, test token, order simulator, Genie chat with tool trace and cart, diet and allergen guardrails, eval script
- Partial: budget is a warning, not a block; tests are minimal; evals partly unverified
- Not done: separate REST Commerce API, streaming replies, order tracking push

## AI usage log
Claude (AI assistant) wrote the code and docs and guided deployment. I set up the accounts, ran, deployed and tested it.
