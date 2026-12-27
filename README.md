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
Not run yet.
