"""Run sample intents against a running app: python evals.py https://your-app 25"""
import json, sys, time, httpx
base = sys.argv[1].rstrip("/"); n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
D = {d["id"]: d for d in json.load(open("dishes.json"))}
rows = []
for it in json.load(open("intents.json"))[:n]:
    ex, prof, calls, turns, bad, err = it["expect"], it["profile"], 0, [], [], ""
    cart, ordered, start = {"lines": [], "total": 0}, False, time.time()
    try:
        with httpx.Client(base_url=base, timeout=120) as h:
            token = h.post("/api/eval/token", json=prof).json()["token"]
            def say(m):
                global calls, cart, err
                r = h.post("/chat", json={"token": token, "message": m}).json()
                turns.append(r.get("reply", r.get("error", "")))
                calls += len(r.get("trace", [])); cart = r.get("cart") or cart
                if "error" in r or turns[-1].startswith("AI service"): err = turns[-1][:80]
                return r
            say(it["text"])
            if not cart["lines"] and not err: say("Pick the best match and add it to the cart, then preview.")
            for l in cart["lines"]:
                d = D[l["dish_id"]]; al = str(d["allergens"]).lower()
                if any(a.lower() in al for a in prof.get("allergens", [])): bad.append("allergen")
                if prof["diet"] in ("veg", "jain") and d["veg_type"] != "veg": bad.append("diet")
            if "max_total" in ex and cart["total"] > ex["max_total"]: bad.append("budget")
            if cart["lines"] and not err: ordered = say("yes")["reply"].startswith("Order placed")
    except Exception as e:
        err = repr(e)[:80]
    manual = sorted(set(ex) - {"diet_ok", "no_allergen", "max_total", "confirm_before_order"})
    rows.append((it["id"], ordered and not bad and not err and not manual, bad, calls, time.time() - start, manual, err, it["text"][:80], [t[:300] for t in turns]))
    print(rows[-1][:7], flush=True); time.sleep(20)
N = len(rows)
report = f"Intents: {N}\nTask success: {sum(r[1] for r in rows)}/{N}\nConstraint violations: {sum(len(r[2]) for r in rows)}\nAvg tool calls: {sum(r[3] for r in rows)/N:.1f}\nAvg latency: {sum(r[4] for r in rows)/N:.1f}s\nNeeds manual check: {[r[0] for r in rows if r[5]]}\nErrors: {[r[0] for r in rows if r[6]]}\nCost: Gemini API key; tokens not measured.\n"
print(report); open("eval_results.txt", "w", encoding="utf-8").write(report + "\n" + "\n".join(map(str, rows)))
