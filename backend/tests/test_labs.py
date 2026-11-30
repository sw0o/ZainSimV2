from conftest import key_of, opn, play, start
from zainsim.labs.provider import SIM, capabilities
from zainsim.netsim.cli import Session
from zainsim.netsim.engine import Network


def find(user, a, ty):
    return next(i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] == ty)


def test_lab_state_survives_restart_by_replay(user, db):
    a = start(user)
    p = find(user, a, "config")
    v = key_of(db, opn(user, a, p)["question"]["code"])
    play(user, a, p, v)
    dev = v.key["reference"][0][0]
    base = f"/api/attempts/{a}/q/{p}/lab"
    user.post(base + "/exec", json={"device": dev, "line": "end"})
    before = user.post(base + "/exec", json={"device": dev, "line": "show running-config"}).json()
    SIM._labs.clear()
    after = user.post(base + "/exec", json={"device": dev, "line": "show running-config"}).json()
    assert before["output"] == after["output"] and before["prompt"] == after["prompt"]


def test_reset_restores_initial_state_and_isolates(user, db):
    a = start(user)
    p = find(user, a, "config")
    v = key_of(db, opn(user, a, p)["question"]["code"])
    play(user, a, p, v)
    assert user.post(f"/api/attempts/{a}/q/{p}/check").json()["score"] == 1
    r = user.post(f"/api/attempts/{a}/q/{p}/lab/reset").json()
    assert r["epoch"] == 1 and r["history"] == []
    assert user.post(f"/api/attempts/{a}/q/{p}/check").json()["score"] < 0.4
    b = start(user, 2)
    assert user.post(f"/api/attempts/{b}/q/{find(user, b, 'config')}/lab").json()["history"] == []


def test_partial_credit_and_evidence(user, db):
    a = start(user)
    p = find(user, a, "lab")
    v = key_of(db, opn(user, a, p)["question"]["code"])
    dev, lines = v.key["reference"][0]
    base = f"/api/attempts/{a}/q/{p}/lab"
    user.post(base)
    for ln in ["enable", "configure terminal"] + lines:
        user.post(base + "/exec", json={"device": dev, "line": ln})
    user.post(f"/api/attempts/{a}/submit")
    r = user.get(f"/api/attempts/{a}/review/{p}").json()
    assert 0 < r["score"] < 0.8 and r["lab"]["authentic"] is False
    ev = r["lab"]["evidence"]
    assert ev["state"] and any(c["passed"] for c in ev["checks"]) and not all(c["passed"] for c in ev["checks"])
    assert all(c["evidence"] for c in ev["checks"])


def test_capabilities_are_honest():
    c = {x["provider"]: x for x in capabilities()}
    assert c["zainsim"]["available"] and not c["zainsim"]["authentic"]
    assert not c["gns3"]["available"] and not c["cml"]["available"]


def test_sandbox(user):
    s = user.post("/api/sandbox").json()
    assert len(s["devices"]) == 9
    assert user.post("/api/sandbox/exec", json={"device": "R1", "line": "enable"}).json()["prompt"] == "R1#"
    assert "show" in user.post("/api/sandbox/assist", json={"device": "R1", "line": "sh?"}).json()["help"]
    assert user.post("/api/sandbox/assist", json={"device": "R1", "line": "conf"}).json()["line"] == "configure "
    assert user.post("/api/sandbox/exec", json={"device": "nope", "line": "x"}).status_code == 404


# ---------------------------------------------------------------- simulator behaviour
def cfg(n, d, text):
    s = Session(n, d)
    s.mode = "config"
    out = [s.execute(x.strip()) for x in text.split(";")]
    n.ensure()
    return out


def sw(*ifs):
    return {"kind": "switch", "interfaces": list(ifs)}


def test_cli_errors_and_abbreviations():
    n = Network.build({"devices": {"R1": {"kind": "router", "interfaces": ["g0/0"]}}})
    s = Session(n, "R1")
    assert s.execute("show running-config").startswith("% Invalid")
    s.execute("en")
    assert s.execute("sh ip").startswith("% Incomplete")
    assert s.execute("c").startswith("% Ambiguous")
    s.execute("conf t")
    assert s.prompt == "R1(config)#"
    s.execute("int gi 0/0")
    assert s.prompt == "R1(config-if)#"
    assert s.execute("ip address 10.0.0.0 255.255.255.0").startswith("Bad mask")
    assert s.execute("ip address 10.0.0.1 255.0.255.0").startswith("%")
    s.execute("ip add 10.0.0.1 255.255.255.0")
    assert "10.0.0.1" in s.execute("do sh ip int br")
    s.execute("router ospf 1")
    assert s.prompt == "R1(config-router)#"
    s.execute("end")
    assert s.prompt == "R1#"


def test_native_mismatch_and_dtp():
    n = Network.build({"devices": {"A": sw("g0/1"), "B": sw("g0/1")}, "links": [["A", "g0/1", "B", "g0/1"]]})
    assert n.ifc("A", "GigabitEthernet0/1").oper_mode == "access"
    cfg(n, "A", "vlan 10;int g0/1;switchport mode dynamic desirable")
    assert n.ifc("B", "GigabitEthernet0/1").oper_mode == "trunk"
    cfg(n, "B", "vlan 10;int g0/1;switchport mode trunk;switchport trunk native vlan 10")
    assert n.stp["A"][1].ports["GigabitEthernet0/1"].state == "BKN"


def test_floating_static_and_recursive():
    n = Network.build({"devices": {"R1": {"kind": "router", "interfaces": ["g0/0", "g0/1"], "config": ["int g0/0", "ip address 10.0.0.1 255.255.255.252", "no shut", "int g0/1", "ip address 10.0.1.1 255.255.255.252", "no shut", "ip route 9.0.0.0 255.0.0.0 10.0.0.2", "ip route 9.0.0.0 255.0.0.0 10.0.1.2 5", "ip route 8.0.0.0 255.0.0.0 9.9.9.9"]}, "R2": {"kind": "router", "interfaces": ["g0/0", "g0/1"], "config": ["int g0/0", "ip address 10.0.0.2 255.255.255.252", "no shut", "int g0/1", "ip address 10.0.1.2 255.255.255.252", "no shut"]}}, "links": [["R1", "g0/0", "R2", "g0/0"], ["R1", "g0/1", "R2", "g0/1"]]})
    assert n.lookup("R1", "9.1.1.1").hops[0][0] == "10.0.0.2" and n.lookup("R1", "8.1.1.1").hops[0] == ("9.9.9.9", "GigabitEthernet0/0")
    cfg(n, "R1", "int g0/0;shutdown")
    assert n.lookup("R1", "9.1.1.1").hops[0][0] == "10.0.1.2" and n.lookup("R1", "8.1.1.1").hops[0][1] == "GigabitEthernet0/1"


def test_hsrp_and_dr_are_not_preemptive():
    r = lambda i: {"kind": "router", "interfaces": ["g0/0"], "config": ["int g0/0", f"ip address 10.0.0.{i} 255.255.255.0", "no shut", "standby 1 ip 10.0.0.254", "router ospf 1", "network 0.0.0.0 255.255.255.255 area 0"]}
    n = Network.build({"devices": {"R1": r(1), "R2": r(2), "S": sw("g0/1", "g0/2")}, "links": [["R1", "g0/0", "S", "g0/1"], ["R2", "g0/0", "S", "g0/2"]]})
    g = "GigabitEthernet0/0"
    assert n.hsrp_state[("R2", g, 1)] == "Active" and n.dr_role[("R2", g)] == "DR"
    cfg(n, "R1", "int g0/0;standby 1 priority 200;ip ospf priority 200")
    assert n.hsrp_state[("R2", g, 1)] == "Active" and n.dr_role[("R2", g)] == "DR"
    cfg(n, "R1", "int g0/0;standby 1 preempt")
    assert n.hsrp_state[("R1", g, 1)] == "Active"
    cfg(n, "R2", "int g0/0;shutdown")
    cfg(n, "R2", "int g0/0;no shutdown")
    n.settle()  # the switch port passes listening and learning before R2 is heard again
    assert n.dr_role[("R1", g)] == "DR" and n.dr_role[("R2", g)] == "BDR"


def test_bpduguard_errdisable_and_recovery():
    n = Network.build({"devices": {"A": sw("g0/1"), "B": sw("g0/1")}, "links": [["A", "g0/1", "B", "g0/1"]]})
    cfg(n, "A", "int g0/1;spanning-tree bpduguard enable")
    f = n.ifc("A", "GigabitEthernet0/1")
    assert f.err_disabled and not f.link
    cfg(n, "A", "int g0/1;no spanning-tree bpduguard enable")
    assert f.err_disabled
    cfg(n, "A", "int g0/1;shutdown;no shutdown")
    assert f.link


def test_navigation_is_not_a_configuration_change(user, db):
    from sqlalchemy import select
    from zainsim.models import LabEvent, LabInstance
    from zainsim.models import User
    uid = user.get("/api/auth/me").json()["id"]
    user.post("/api/sandbox")
    for ln in ("enable", "configure terminal", "interface g0/0", "exit", "hostname X", "hostname X", "end", "show ip route"):
        user.post("/api/sandbox/exec", json={"device": "R1", "line": ln})
    li = db.scalar(select(LabInstance).where(LabInstance.user_id == uid))
    assert [e.line for e in db.scalars(select(LabEvent).where(LabEvent.instance_id == li.id)) if e.changed] == ["hostname X"]
