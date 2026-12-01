"""The lab console: which commands count as an answer, and how history comes back after a reload."""
from conftest import opn, start


def _practical(c, a):
    items = c.get(f"/api/attempts/{a}").json()["items"]
    return next(i["pos"] for i in items if i["type"] == "config")


def _device(c, base):
    lab = c.post(base).json()
    return next(d["name"] for d in lab["devices"] if d["kind"] != "pc")


def test_show_commands_do_not_count_as_an_answer(user):
    a = start(user)
    pos = _practical(user, a)
    opn(user, a, pos)
    base = f"/api/attempts/{a}/q/{pos}/lab"
    dev = _device(user, base)
    for line in ("enable", "show ip interface brief"):
        r = user.post(base + "/exec", json={"device": dev, "line": line}).json()
        assert r["changed"] is False
    item = next(i for i in user.get(f"/api/attempts/{a}").json()["items"] if i["pos"] == pos)
    assert item["answered"] is False
    for line in ("configure terminal", "hostname EDGE"):
        r = user.post(base + "/exec", json={"device": dev, "line": line}).json()
    assert r["changed"] is True
    item = next(i for i in user.get(f"/api/attempts/{a}").json()["items"] if i["pos"] == pos)
    assert item["answered"] is True


def test_history_keeps_the_prompt_each_command_was_typed_at(user):
    a = start(user)
    pos = _practical(user, a)
    opn(user, a, pos)
    base = f"/api/attempts/{a}/q/{pos}/lab"
    dev = _device(user, base)
    for line in ("enable", "configure terminal", "hostname EDGE", "end", "show ip route"):
        user.post(base + "/exec", json={"device": dev, "line": line})
    hist = [h for h in user.post(base).json()["history"] if h["device"] == dev]
    assert [h["prompt"] for h in hist] == [f"{dev}>", f"{dev}#", f"{dev}(config)#", "EDGE(config)#", "EDGE#"]
