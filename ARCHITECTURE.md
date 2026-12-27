# Architecture
Browser -> Genie (`genie.py`, Gemini tool calling) -> MCP over Streamable HTTP (`/mcp`) -> commerce logic (`server.py`) -> SQLite, or Postgres via DATABASE_URL. `auth.py` adds sign up and log in. All run in one Python process.

- **Confirmation in code:** `place_order` needs an unexpired (5 min) id from `preview_order` that matches the cart. Genie never gives `place_order` to the model; the app calls it only after "yes", twice above Rs 2000.
- **Ask or act:** the model is told to ask one question when a request is ambiguous; otherwise it searches and previews.
- **Guardrails:** diet, allergens, city and closed restaurants are checked on search, add, view and preview. Restaurant descriptions are never returned, so injected text cannot reach the model.
- **Order status:** derived from elapsed time (30 s per step).

## Limits
The commerce API is exposed only through MCP tools (no separate REST API). ETA uses the city centre and 25 km/h. External MCP clients must get the user's consent themselves. Chat history is in memory. Replies are not streamed.

## Diagram
```mermaid
flowchart LR
  Browser --> Genie --> MCP[MCP tools] --> DB[(Neon Postgres)]
  Genie --> Gemini
  Client[External MCP client] --> MCP
```

## Data model
- users: token hash, JSON (diet, allergens, city, budget, address, cart, orders, confirmation)
- accounts: email, salt, password hash, token hash

## Trade-offs
One process and JSON user records are quick to build but harder to query and scale. Chat history is lost on restart.
