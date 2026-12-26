# Twiggy Genie (MCP server)

Run: `pip install -r requirements.txt && uvicorn server:app --port 8000`

Token: `curl -X POST localhost:8000/api/eval/token -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'`

Check: `npx @modelcontextprotocol/inspector`, transport Streamable HTTP, URL `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.

Not built yet: sign up/login, Genie web chat, evals, ARCHITECTURE.md, tests.
