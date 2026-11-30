"""Run: python tests.py  - walks the demo flow and checks the balance maths."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import app

c = app.app.test_client()
say = lambda t: c.post("/api/talk", json={"text": t}).get_json()
bal = lambda: c.get("/api/summary").get_json()["b"]["balance"]

assert bal() == 1050                      # sample data: 4050 earned - 1500 advances - 1500 paid
r = say("ఈ రోజు పనికి వెళ్ళాను, రోజుకు ₹600")
assert r["pending"] and bal() == 1050     # nothing saved until the worker confirms
say("అవును"); assert bal() == 1650
say("₹300 అడ్వాన్స్ తీసుకున్నాను"); say("అవును"); assert bal() == 1350
say("వెనక్కి"); assert bal() == 1650      # undo removes the last entry
say("అర్ధ రోజు పని చేశాను, ₹600"); say("అవును"); assert bal() == 1950
say("నిన్న రెండు రోజులు పని చేశాను"); say("రెండు కాదు, మూడు"); say("అవును")
assert bal() == 1950 + 1800               # spoken correction, rate reused from last entry
b = c.get("/api/summary").get_json()["b"]
assert b["balance"] == b["earned"] - b["advances"] - b["payments"]
print(say("నా బాకీ ఎంత? ఎలా లెక్కించారు?")["reply"])
print("all tests passed")
