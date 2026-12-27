"""python test_guardrails.py"""
import os
os.environ["DB"] = ":memory:"; os.environ.pop("DATABASE_URL", None)
from server import D, R, violation

def user(d, diet="nonveg", allergens=()):
    return {"diet": diet, "allergens": list(allergens), "city": R[d["restaurant_id"]]["city"]}

meat = next(d for d in D.values() if d["veg_type"] == "nonveg")
assert violation(user(meat, "veg"), meat) and violation(user(meat, "jain"), meat)
nut = next(d for d in D.values() if d["allergens"])
a = nut["allergens"]; a = a.split(";")[0] if isinstance(a, str) else a[0]
assert "allergen" in violation(user(nut, allergens=[a]), nut)
closed = [d for d in D.values() if not R[d["restaurant_id"]]["is_open"]]
assert all(violation(user(d), d) for d in closed)
print("All guardrail tests passed")
