"""Sign up and log in (PBKDF2 password hashes). Entry point: uvicorn auth:app"""
import hashlib, hmac, json, secrets
from starlette.responses import JSONResponse
import genie
from server import mcp, db, key, R

db.execute("CREATE TABLE IF NOT EXISTS accounts(email TEXT PRIMARY KEY, salt TEXT, hash TEXT, token TEXT)")
pw = lambda p, s: hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(s), 200_000).hex()
bad = lambda m: JSONResponse({"error": m}, 400)

@mcp.custom_route("/signup", methods=["POST"])
async def signup(req):
    p = await req.json()
    email, password = p.get("email", "").strip().lower(), p.get("password", "")
    if "@" not in email or len(password) < 8: return bad("Enter an email and a password of 8+ characters")
    if p.get("diet") not in ("veg", "jain", "eggetarian", "nonveg") or p.get("city", "").lower() not in {r["city"].lower() for r in R.values()}: return bad("Choose a diet and a supported city")
    if db.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone(): return bad("Account exists, log in instead")
    token, salt = secrets.token_urlsafe(32), secrets.token_hex(16)
    user = {"diet": p["diet"], "allergens": p.get("allergens", []), "city": p["city"], "budget": p.get("budget", 0), "address": p.get("address", "")[:200], "cart": {}, "orders": [], "confirm": None}
    db.execute("INSERT INTO users VALUES(?,?)", (key(token), json.dumps(user)))
    db.execute("INSERT INTO accounts VALUES(?,?,?,?)", (email, salt, pw(password, salt), key(token)))
    return JSONResponse({"token": token})

@mcp.custom_route("/login", methods=["POST"])
async def login(req):
    p = await req.json()
    email = p.get("email", "").strip().lower()
    row = db.execute("SELECT salt,hash,token FROM accounts WHERE email=?", (email,)).fetchone()
    if not row or not hmac.compare_digest(pw(p.get("password", ""), row[0]), row[1]): return bad("Wrong email or password")
    token = secrets.token_urlsafe(32)
    db.execute("UPDATE users SET token=? WHERE token=?", (key(token), row[2]))
    db.execute("UPDATE accounts SET token=? WHERE email=?", (key(token), email))
    return JSONResponse({"token": token})

genie.PAGE = genie.PAGE.replace('<button onclick="start()">Start</button>',
    '<input id="email" placeholder="email"><input id="pass" type="password" placeholder="password (8+)"><input id="addr" placeholder="address">'
    '<button onclick="start(\'/signup\')">Sign up</button><button onclick="start(\'/login\')">Log in</button>'
).replace("async function start(){const r=await post('/api/eval/token',{", "async function start(u){const r=await post(u,{email:$('email').value,password:$('pass').value,address:$('addr').value,")
app = mcp.streamable_http_app()
