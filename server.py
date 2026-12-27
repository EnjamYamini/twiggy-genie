import hashlib, json, math, os, secrets, sqlite3, time, uuid
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP, Context
from starlette.responses import JSONResponse

R = {r["id"]: r for r in json.load(open("restaurants.json"))}
D = {d["id"]: d for d in json.load(open("dishes.json"))}
class PG:
    """Permanent storage when DATABASE_URL (Postgres) is set."""
    def __init__(self, url): self.url = url
    def execute(self, sql, args=()):
        import psycopg
        with psycopg.connect(self.url, autocommit=True) as c:
            cur = c.execute(sql.replace("?", "%s"), args)
            rows = cur.fetchall() if cur.description else []
        return type("R", (), {"fetchone": lambda _: rows[0] if rows else None})()
url = os.getenv("DATABASE_URL")
db = PG(url) if url else sqlite3.connect(os.getenv("DB", "twiggy.db"), check_same_thread=False, isolation_level=None)
db.execute("CREATE TABLE IF NOT EXISTS users(token TEXT PRIMARY KEY, data TEXT)")
mcp = FastMCP("twiggy", host="0.0.0.0", stateless_http=True)
key = lambda t: hashlib.sha256(t.encode()).hexdigest()

class Item(BaseModel):
    dish_id: str; name: str; price: int; veg_type: str; spice_level: int; allergens: list[str]; eta_min: int; restaurant_id: str; restaurant: str; rating: float
class Items(BaseModel):
    items: list[Item]
class Line(BaseModel):
    dish_id: str; name: str; qty: int; price: int
class Cart(BaseModel):
    lines: list[Line]; total: int; over_budget: bool; needs_high_value_confirm: bool
class Preview(Cart):
    confirmation_id: str; expires_in_sec: int
class Order(BaseModel):
    order_id: str; status: str; total: int

def user(ctx):
    token = ctx.request_context.request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    row = db.execute("SELECT data FROM users WHERE token=?", (key(token),)).fetchone()
    if not row: raise ValueError("Unauthorized: invalid bearer token")
    return key(token), json.loads(row[0])

def save(k, u): db.execute("UPDATE users SET data=? WHERE token=?", (json.dumps(u), k))

def eta(u, d):
    r = R[d["restaurant_id"]]
    lats = [x for x in R.values() if x["city"].lower() == u["city"].lower()]
    la = sum(x["lat"] for x in lats) / len(lats); ln = sum(x["lng"] for x in lats) / len(lats)
    km = 111 * math.hypot(r["lat"] - la, (r["lng"] - ln) * math.cos(math.radians(la)))
    return d["prep_minutes"] + math.ceil(km / 25 * 60)

ALIAS = {"peanuts": ["peanut"], "nut": ["peanut", "tree_nut"],
         "nuts": ["peanut", "tree_nut"], "tree nut": ["tree_nut"],
         "tree nuts": ["tree_nut"], "milk": ["dairy"],
         "lactose": ["dairy"], "wheat": ["gluten"], "eggs": ["egg"]}

def violation(u, d):
    r = R[d["restaurant_id"]]
    al = d["allergens"] or []
    if isinstance(al, str): al = al.split(";")
    mine = {x for a in u["allergens"] for x in ALIAS.get(a.lower().strip(), [a.lower().strip()])}
    bad = {a.lower().strip() for a in al} & mine
    if bad: return f"contains your allergen: {', '.join(bad)}"
    diet, v = u["diet"], d["veg_type"]
    if diet == "veg" and v != "veg": return "not vegetarian"
    if diet == "eggetarian" and v == "nonveg": return "not eggetarian"
    if diet == "jain" and (v != "veg" or not d["jain_friendly"]): return "not Jain friendly"
    if not r["is_open"]: return "restaurant is closed"
    if r["city"].lower() != u["city"].lower(): return "restaurant is not in your city"

def item(u, d):
    r = R[d["restaurant_id"]]
    al = d["allergens"] or []
    return Item(dish_id=d["id"], name=d["name"], price=d["price"], veg_type=d["veg_type"], spice_level=d["spice_level"],
        allergens=al.split(";") if isinstance(al, str) else al, eta_min=eta(u, d), restaurant_id=r["id"], restaurant=r["name"], rating=d["rating"])

def cart(u):
    lines = []
    for i, q in u["cart"].items():
        if why := violation(u, D[i]): raise ValueError(f"{D[i]['name']}: {why}")
        lines.append(Line(dish_id=i, name=D[i]["name"], qty=q, price=D[i]["price"]))
    total = sum(l.qty * l.price for l in lines)
    return Cart(lines=lines, total=total, over_budget=bool(u.get("budget")) and total > u["budget"], needs_high_value_confirm=total > 2000)

@mcp.tool()
def search_restaurants(ctx: Context, query: str = "", cuisine: str = "", max_price: int = 0, min_rating: float = 0, max_eta_min: int = 0, min_spice: int = 0, veg_only: bool = False) -> Items:
    """Search safe dishes from open restaurants in the user's city. Already filtered by diet and allergens."""
    _, u = user(ctx)
    out = []
    for d in D.values():
        r = R[d["restaurant_id"]]
        if violation(u, d) or query.lower() not in d["name"].lower() or cuisine.lower() not in r["cuisine"].lower(): continue
        if (max_price and d["price"] > max_price) or d["rating"] < min_rating or d["spice_level"] < min_spice: continue
        if (veg_only and d["veg_type"] != "veg") or (max_eta_min and eta(u, d) > max_eta_min): continue
        out.append(item(u, d))
    return Items(items=sorted(out, key=lambda x: (-x.rating, x.price))[:15])

@mcp.tool()
def get_menu(ctx: Context, restaurant_id: str) -> Items:
    """Safe dishes on one restaurant's menu."""
    _, u = user(ctx)
    return Items(items=[item(u, d) for d in D.values() if d["restaurant_id"] == restaurant_id and not violation(u, d)])

@mcp.tool()
def add_to_cart(ctx: Context, dish_id: str, qty: int = 1) -> Cart:
    """Set a dish's quantity in the cart; qty 0 removes it."""
    k, u = user(ctx)
    if dish_id not in D or not 0 <= qty <= 20: raise ValueError("Unknown dish or quantity outside 0-20")
    if qty == 0: u["cart"].pop(dish_id, None)
    else:
        if why := violation(u, D[dish_id]): raise ValueError(f"Cannot add: {why}")
        if any(D[i]["restaurant_id"] != D[dish_id]["restaurant_id"] for i in u["cart"]): raise ValueError("Cart has another restaurant; remove it first")
        u["cart"][dish_id] = qty
    u["confirm"] = None
    save(k, u); return cart(u)

@mcp.tool()
def view_cart(ctx: Context) -> Cart:
    """Show the cart."""
    return cart(user(ctx)[1])

@mcp.tool()
def preview_order(ctx: Context) -> Preview:
    """Preview the cart and get a confirmation id. Show it to the user and wait for yes."""
    k, u = user(ctx); c = cart(u)
    if not c.lines: raise ValueError("Cart is empty")
    u["confirm"] = {"id": uuid.uuid4().hex, "exp": time.time() + 300, "cart": u["cart"]}
    save(k, u)
    return Preview(**c.model_dump(), confirmation_id=u["confirm"]["id"], expires_in_sec=300)

def view(o):
    s = o["status"]
    if s != "CANCELLED": s = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"][min(int((time.time() - o["at"]) // 30), 4)]
    return Order(order_id=o["id"], status=s, total=o["total"])

@mcp.tool()
def place_order(ctx: Context, confirmation_id: str, confirm_high_value: bool = False) -> Order:
    """Place the previewed order. Only after the user says yes. Above Rs 2000 ask again and set confirm_high_value."""
    k, u = user(ctx); c = u.get("confirm")
    if not c or c["id"] != confirmation_id or time.time() > c["exp"] or c["cart"] != u["cart"]: raise ValueError("Invalid or expired confirmation id; run preview_order")
    total = cart(u).total
    if total > 2000 and not confirm_high_value: raise ValueError("Above Rs 2000: ask the user to confirm again")
    o = {"id": uuid.uuid4().hex[:8], "at": time.time(), "total": total, "status": "PLACED"}
    u["orders"].append(o); u["cart"] = {}; u["confirm"] = None
    save(k, u); return view(o)

def find(u, oid):
    for o in u["orders"]:
        if o["id"] == oid: return o
    raise ValueError("Order not found")

@mcp.tool()
def track_order(ctx: Context, order_id: str) -> Order:
    """Order status."""
    return view(find(user(ctx)[1], order_id))

@mcp.tool()
def cancel_order(ctx: Context, order_id: str) -> Order:
    """Cancel an order that is not yet out for delivery."""
    k, u = user(ctx); o = find(u, order_id)
    if view(o).status not in ("PLACED", "ACCEPTED", "PREPARING"): raise ValueError("Too late to cancel")
    o["status"] = "CANCELLED"; save(k, u); return view(o)

@mcp.custom_route("/api/eval/token", methods=["POST"])
async def eval_token(req):
    try:
        p = await req.json()
        assert p["diet"] in ("veg", "jain", "eggetarian", "nonveg")
        assert p["city"].lower() in {r["city"].lower() for r in R.values()}
        u = {"diet": p["diet"], "allergens": list(p.get("allergens", [])), "city": p["city"], "budget": p.get("budget", 0), "cart": {}, "orders": [], "confirm": None}
    except Exception:
        return JSONResponse({"error": "need diet and a supported city"}, 400)
    t = secrets.token_urlsafe(32)
    db.execute("INSERT INTO users VALUES(?,?)", (key(t), json.dumps(u)))
    return JSONResponse({"token": t})

app = mcp.streamable_http_app()