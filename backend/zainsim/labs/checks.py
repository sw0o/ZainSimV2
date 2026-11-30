"""Operational-state checks. Every check inspects simulator state, never the
text of the commands the candidate typed, so any valid configuration passes."""
from __future__ import annotations

import ipaddress
import re

from ..netsim.engine import Network
from ..netsim.model import mask_to_plen, parse_ifname, vlan_list
from ..netsim.show import if_config, running_config

KINDS = {}


def kind(name):
    def deco(fn):
        KINDS[name] = fn
        return fn
    return deco


def _if(net, c):
    return net.devices[c["device"]].interfaces.get(parse_ifname(c["iface"]))


@kind("ping")
def _(net: Network, c):
    n = net
    fails = c.get("fail", [])
    if fails:
        n = net.clone()
        for dev, ifn in fails:
            n.ifc(dev, parse_ifname(ifn)).shutdown = True
        n.settle()
    ok, why = n.ping(c["from"], c["to"], c.get("src"))
    return ok == c.get("expect", True), f"ping {c['from']} -> {c['to']}: {why}"


@kind("path")
def _(net, c):
    n = net
    if c.get("fail"):
        n = net.clone()
        for dev, ifn in c["fail"]:
            n.ifc(dev, parse_ifname(ifn)).shutdown = True
        n.settle()
    ifn, _w = n.next_hop(c["from"], None, c["to"])
    src = n.ifc(c["from"], ifn).ip if ifn else None
    ok, path, why, _i = n.trace(c["from"], c["to"], src)
    return ok and c["via"] in path, "path " + " > ".join(path) + f" ({why})"


@kind("iface")
def _(net, c):
    f = _if(net, c)
    if f is None:
        return False, f"{c['device']} {c['iface']} does not exist"
    got, ok = {}, True
    for k, v in c["expect"].items():
        g = {"up": f.proto, "ip": f"{f.ip}/{f.plen}" if f.ip else None, "err_disabled": bool(f.err_disabled),
             "portfast": net.eff_portfast(net.devices[c["device"]], f), "bpduguard": net.eff_bpduguard(net.devices[c["device"]], f),
             "admin_up": not f.shutdown, "description": f.description, "allowed": sorted(f.allowed) if f.allowed is not None else "all"}.get(k, getattr(f, k, None))
        if k == "allowed" and isinstance(v, str) and v != "all":
            v = sorted(vlan_list(v))
        got[k] = g
        ok = ok and g == v
    return ok, f"{c['device']} {f.name}: {got}"


@kind("vlan")
def _(net, c):
    v = net.devices[c["device"]].vlans.get(c["vid"])
    ok = v is not None and not v.shutdown and (c.get("name") is None or v.name.lower() == c["name"].lower())
    return ok, f"{c['device']} VLAN {c["vid"]}: {v.name if v else 'missing'}"


@kind("route")
def _(net, c):
    net.ensure()
    p = ipaddress.ip_network(c["prefix"])
    r = next((r for r in net.rib[c["device"]] if r.net == p and r.code != "L"), None)
    if c.get("absent"):
        return r is None, f"{c['device']} {p}: {'absent' if r is None else 'present'}"
    ok = r is not None
    if ok and "code" in c:
        ok = r.code.startswith(c["code"])
    if ok and "nh" in c:
        ok = {h[0] for h in r.hops} == set(c["nh"] if isinstance(c["nh"], list) else [c["nh"]])
    if ok and "ad" in c:
        ok = r.ad == c["ad"]
    if ok and "metric" in c:
        ok = r.metric == c["metric"]
    return ok, f"{c['device']} {p}: " + (f"{r.code} [{r.ad}/{r.metric}] via {[h[0] or h[1] for h in r.hops]}" if r else "not in table")


@kind("route_after_fail")
def _(net, c):
    n = net.clone()
    for dev, ifn in c["fail"]:
        n.ifc(dev, parse_ifname(ifn)).shutdown = True
    n.settle()
    return KINDS["route"](n, c)


@kind("no_static")
def _(net, c):
    s = net.devices[c["device"]].static
    return not s, f"{c['device']}: {len(s)} static routes configured"


@kind("ospf_nbr")
def _(net, c):
    ns = [n for n in net.ospf_nbrs[c["device"]] if n.dev == c["peer"] and n.routes and n.state in c.get("states", ["FULL"])]
    return bool(ns), f"{c['device']} neighbours: {[(n.dev, n.state) for n in net.ospf_nbrs[c['device']]]}"


@kind("ospf_role")
def _(net, c):
    r = net.dr_role.get((c["device"], parse_ifname(c["iface"])))
    return r == c["role"], f"{c['device']} {c['iface']}: {r}"


@kind("ospf")
def _(net, c):
    ps = list(net.devices[c["device"]].ospf.values())
    if not ps:
        return False, "OSPF not running"
    p, ok, got = ps[0], True, {}
    en = net.ospf_en[c["device"]]
    if "rid" in c:
        got["rid"] = p.active_rid
        ok = ok and p.active_rid == c["rid"]
    for i in c.get("passive", []):
        n = parse_ifname(i)
        got[i] = "passive" if n in en and p.is_passive(n) else "enabled" if n in en else "not in OSPF"
        ok = ok and n in en and p.is_passive(n)
    for i, cost in c.get("cost", {}).items():
        n = parse_ifname(i)
        got[i] = net.ospf_cost(p, net.ifc(c["device"], n)) if n in en else None
        ok = ok and got[i] == cost
    for i in c.get("disabled", []):
        n = parse_ifname(i)
        got[i] = n in en
        ok = ok and n not in en
    if "ref_bw" in c:
        got["ref_bw"] = p.ref_bw
        ok = ok and p.ref_bw == c["ref_bw"]
    return ok, f"{c['device']} OSPF {got}"


@kind("stp_root")
def _(net, c):
    s = net.stp.get(c["device"], {}).get(c["vlan"])
    return bool(s) and s.root_dev == c["device"], f"VLAN {c['vlan']} root: {s.root_dev if s else None}"


@kind("stp_port")
def _(net, c):
    s = net.stp.get(c["device"], {}).get(c["vlan"])
    p = s.ports.get(parse_ifname(c["iface"])) if s else None
    ok = p is not None and (c.get("role") in (None, p.role)) and (c.get("state") in (None, p.state))
    return ok, f"{c['device']} {c['iface']} VLAN {c['vlan']}: {(p.role, p.state) if p else None}"


@kind("stp_mode")
def _(net, c):
    m = net.devices[c["device"]].stp_mode
    return m == c["mode"], f"{c['device']}: {m}"


@kind("etherchannel")
def _(net, c):
    d = net.devices[c["device"]]
    po = d.interfaces.get(f"Port-channel{c['num']}")
    ms = net.members(d, po) if po else []
    bundled = sum(m.bundle == "P" for m in ms)
    proto = {"active": "lacp", "passive": "lacp", "desirable": "pagp", "auto": "pagp", "on": "on"}.get(ms[0].channel[1]) if ms else None
    ok = bundled == c["members"] and (c.get("proto") in (None, proto)) and po.proto
    if ok and "layer" in c:
        ok = (2 if po.switchport else 3) == c["layer"]
    return ok, f"{c['device']} Po{c['num']}: {bundled} bundled, protocol {proto}"


@kind("hsrp")
def _(net, c):
    k = (c["device"], parse_ifname(c["iface"]), c["num"])
    f = _if(net, c)
    h = f.hsrp.get(c["num"]) if f else None
    st = net.hsrp_state.get(k)
    ok = h is not None and c.get("state") in (None, st) and c.get("vip") in (None, h.vip) \
        and c.get("preempt") in (None, h.preempt) and c.get("version") in (None, f.hsrp_version)
    return ok, f"{c['device']} {c['iface']} group {c['num']}: {st}, vip {h.vip if h else None}, preempt {h.preempt if h else None}"


@kind("config")
def _(net, c):
    d = net.devices[c["device"]]
    f = d.interfaces.get(parse_ifname(c["iface"])) if c.get("iface") else None
    text = "\n".join(if_config(d, f)) if f else running_config(d)
    hit = re.search(c["regex"], text, re.I | re.M) is not None
    return hit != c.get("absent", False), f"{c['device']}: /{c['regex']}/ {'found' if hit else 'not found'}"


@kind("device")
def _(net, c):
    d = net.devices[c["device"]]
    got = {k: getattr(d, k) for k in c["expect"]}
    return got == c["expect"], f"{c['device']}: " + str({k: ('set' if 'secret' in k or 'password' in k and v else v) for k, v in got.items()})


@kind("saved")
def _(net, c):
    d = net.devices[c["device"]]
    if c.get("regex") and not re.search(c["regex"], d.startup or "", re.I | re.M):
        return False, f"{c['device']}: the required setting is not in the startup-config"
    return d.startup == running_config(d), f"{c['device']}: startup-config {'matches' if d.startup == running_config(d) else 'differs from'} running-config"


def run_check(net: Network, c: dict) -> tuple[bool, str]:
    net.ensure()
    try:
        return KINDS[c["kind"]](net, c)
    except (KeyError, AttributeError) as e:
        return False, f"state missing: {e}"


def run_checks(net: Network, checks: list[dict]) -> list[dict]:
    """Checks judge the converged network: timers are fast-forwarded on a copy, so a
    candidate who submits while STP is still listening is graded on the final state."""
    net = net.clone()
    net.settle()
    out = []
    for c in checks:
        ok, ev = run_check(net, c)
        out.append({"id": c["id"], "desc": c["desc"], "weight": c.get("weight", 1), "group": c.get("group", "functionality"),
                    "preserve": c.get("preserve", False), "passed": bool(ok), "evidence": ev})
    return out


def score_checks(results: list[dict]) -> float:
    """Goal checks earn weighted credit; 'preserve' checks scale the result so that
    breaking something that already worked costs marks but never earns them."""
    goals = [r for r in results if not r["preserve"]]
    keep = [r for r in results if r["preserve"]]
    if not goals:
        return 0.0
    g = sum(r["weight"] for r in goals if r["passed"]) / sum(r["weight"] for r in goals)
    if keep:
        g *= sum(r["weight"] for r in keep if r["passed"]) / sum(r["weight"] for r in keep)
    return round(g, 6)
