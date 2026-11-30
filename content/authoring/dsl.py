"""Authoring helpers. See QUESTION_AUTHORING_GUIDE.md."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from zainsim.content.taxonomy import MISCONCEPTIONS, S  # noqa: E402
from zainsim.netsim.cli import Session  # noqa: E402
from zainsim.netsim.engine import Network  # noqa: E402

EST = {"single": (30, 55, 75), "multi": (45, 70, 90), "dnd": (50, 75, 100), "dropdown": (45, 70, 95), "exhibit": (60, 85, 115),
       "config": (150, 180, 270), "troubleshoot": (240, 270, 300), "lab": (600, 750, 900)}
DIFF = {"E": "easy", "M": "medium", "H": "hard"}
BANK: dict[str, list[dict]] = {"1": [], "2": [], "3": [], "R": [], "X": []}
CUR = "1"
FAMILY = None  # template name of generated items; an exam takes few items of one family

HINTS = {
    "fund": "Start from what the device, cable or layer is responsible for.", "ios": "Check which CLI mode the prompt shows and what each column of the output reports.",
    "eth": "Switches learn from source addresses and forward on destination addresses.", "ip": "Separate what stays constant end to end from what changes at each hop.",
    "sub": "Write the mask's interesting octet, find the block size, then list the block boundaries.", "rt": "Find every route that contains the destination, then pick the longest prefix.",
    "vlan": "Work out whether the frame is tagged on each link and which VLAN an untagged frame joins.", "ivr": "Follow the VLAN to its gateway interface and check every condition for that interface to be up.",
    "stp": "Root bridge first, then one root port per switch, then one designated port per segment. Lower is better at every step.",
    "ec": "Compare the mode pair first, then every setting that members must share.", "dyn": "Longest prefix, then administrative distance, then metric.",
    "ospf": "List the parameters that must match, then compare both ends.", "fhrp": "Compare priority, then IP address, and check whether preemption is configured.", "l4": "Ask whether the application needs reliability, ordering or flow control.",
}


def trial(n):
    global CUR
    CUR = str(n)


def pages(txt):
    out = []
    for p in str(txt).split(","):
        a, _, b = p.partition("-")
        out.append([int(a), int(b or a)])
    return out


def _add(typ, diff, skills, pg, stem, body, key, expl, exhibits=None, hint=None, verify=("author-reviewed", "Written and reviewed against the cited pages and Cisco documentation knowledge; no computed check.")):
    sk = skills.split()
    for s in sk:
        assert s in S, s
    n, pgs, obj, off = S[sk[0]]
    q = {"type": typ, "difficulty": DIFF[diff], "domain": sk[0].split(".")[0], "skills": sk, "pages": pages(pg or pgs), "objective": obj, "official": off, "stem": stem, "exhibits": exhibits or [],
         "body": body, "key": key, "explanation": expl, "hint": hint or HINTS[sk[0].split(".")[0]], "est_seconds": EST[typ]["EMH".index(diff)], "verification": {"method": verify[0], "detail": verify[1], **({"family": FAMILY} if FAMILY and CUR == "X" else {})}}
    BANK[CUR].append(q)
    return q


def _choice(rights, wrongs):
    """Options receive ids by a stable hash order so the id never reveals the key."""
    import hashlib
    opts = [(r, True, None) for r in rights]
    for w in wrongs:
        t, m = w if isinstance(w, tuple) else (w, None)
        assert m is None or m in MISCONCEPTIONS, m
        opts.append((t, False, m))
    assert len({o[0] for o in opts}) == len(opts), ("duplicate options", opts)
    opts.sort(key=lambda o: hashlib.sha256(("zs" + str(o[0])).encode()).hexdigest())
    ids = "abcdefgh"
    return ([{"id": ids[i], "text": str(o[0])} for i, o in enumerate(opts)], [ids[i] for i, o in enumerate(opts) if o[1]], {ids[i]: o[2] for i, o in enumerate(opts) if o[2]})


def _vf(calc, right):
    if calc is None:
        return {}
    got = calc() if callable(calc) else calc
    assert str(got) == str(right), f"oracle says {got!r}, key says {right!r}"
    return {"verify": ("oracle", f"Key recomputed by independent code: {got}")}


def q1(d, sk, pg, stem, right, wrongs, expl, ex=None, calc=None, hint=None):
    o, c, m = _choice([right], wrongs)
    assert len(o) == 4, (len(o), stem)
    return _add("single", d, sk, pg, stem, {"options": o, "select": 1}, {"correct": c, "misconceptions": m}, expl, ex, hint, **_vf(calc, right))


def qm(d, sk, pg, stem, rights, wrongs, expl, ex=None, calc=None):
    o, c, m = _choice(rights, wrongs)
    assert len(o) in (5, 6), (len(o), stem)
    return _add("multi", d, sk, pg, stem, {"options": o, "select": len(rights)}, {"correct": c, "misconceptions": m}, expl, ex, **_vf(calc, rights))


def qx(d, sk, pg, stem, exhibits, right, wrongs, expl, calc=None, sim=False):
    rights = right if isinstance(right, list) else [right]
    o, c, m = _choice(rights, wrongs)
    assert len(o) in (4, 5, 6), (len(o), stem)
    kw = _vf(calc, right)
    if sim:
        kw = {"verify": ("simulator", "Exhibit output generated by the simulator; key asserted against simulator state.")}
        assert calc is not None
    return _add("exhibit", d, sk, pg, stem, {"options": o, "select": len(rights)}, {"correct": c, "misconceptions": m}, expl, exhibits, **kw)


def _ids(xs, p):
    import hashlib
    o = sorted(xs, key=lambda x: hashlib.sha256((p + x).encode()).hexdigest())
    return {x: f"{p}{i + 1}" for i, x in enumerate(o)}


def dmatch(d, sk, pg, stem, pairs, expl, extra=(), ex=None, calc=None):
    ii = _ids(list(pairs), "i")
    tg = list(pairs.values()) + list(extra)
    assert len(set(tg)) == len(tg), tg
    ti = _ids(tg, "t")
    return _add("dnd", d, sk, pg, stem, {"mode": "match", "items": [{"id": ii[k], "text": k} for k in pairs], "targets": [{"id": ti[t], "text": t} for t in tg]}, {"map": {ii[k]: ti[v] for k, v in pairs.items()}}, expl, ex, **_vf(calc, pairs))


def dclass(d, sk, pg, stem, buckets, expl, ex=None, calc=None):
    items = [x for v in buckets.values() for x in v]
    assert len(set(items)) == len(items)
    ii = _ids(items, "i")
    ti = {b: f"t{n + 1}" for n, b in enumerate(buckets)}
    return _add("dnd", d, sk, pg, stem, {"mode": "classify", "items": [{"id": ii[x], "text": x} for x in items], "targets": [{"id": ti[b], "text": b} for b in buckets]}, {"map": {ii[x]: ti[b] for b, v in buckets.items() for x in v}}, expl, ex, **_vf(calc, buckets))


def dorder(d, sk, pg, stem, seq, expl, ex=None):
    ii = _ids(seq, "i")
    return _add("dnd", d, sk, pg, stem, {"mode": "order", "items": [{"id": ii[x], "text": x} for x in seq], "targets": []}, {"order": [ii[x] for x in seq]}, expl, ex)


def dlabel(d, sk, pg, stem, topo, slots, labels, expl, verify):
    """slots: {port: (x, y, role)}. Roles repeat, so ports are placed into role classes and drawn on the topology."""
    ii = _ids(list(slots), "i")
    ti = {lab: f"t{n + 1}" for n, lab in enumerate(labels)}
    return _add("dnd", d, sk, pg, stem, {"mode": "classify", "items": [{"id": ii[s], "text": s} for s in slots], "targets": [{"id": ti[lab], "text": lab} for lab in labels], "topo": topo, "spots": {ii[s]: [slots[s][0], slots[s][1]] for s in slots}},
                {"map": {ii[s]: ti[slots[s][2]] for s in slots}}, expl, [], verify=verify)


def dd(d, sk, pg, stem, template, blanks, expl, code=True, ex=None, calc=None):
    b, key, mis = {}, {}, {}
    for k, (right, wrongs) in blanks.items():
        assert "{{" + k + "}}" in template, k
        opts = [right]
        for w in wrongs:
            t, m = w if isinstance(w, tuple) else (w, None)
            opts.append(t)
            if m:
                assert m in MISCONCEPTIONS, m
                mis[f"{k}={t}"] = m
        assert len(set(opts)) == len(opts), opts
        b[k], key[k] = sorted(opts), right
    kw = {}
    if calc is not None:
        got = calc() if callable(calc) else calc
        assert got, "dropdown oracle failed"
        kw = {"verify": ("oracle" if got is True else "simulator", "Completed configuration or values checked by code.")}
    return _add("dropdown", d, sk, pg, stem, {"template": template, "blanks": b, "code": code}, {"blanks": key, "misconceptions": mis}, expl, ex, **kw)


# ------------------------------------------------------------ exhibits
def cli(title, text):
    return {"kind": "cli", "title": title, "text": text}


def topo_public(t):
    return {"devices": {n: {"kind": d["kind"], "x": d.get("x", 100), "y": d.get("y", 100), "ip": d.get("ip"), "gw": d.get("gw"), "note": d.get("note")} for n, d in t["devices"].items()}, "links": t.get("links", []), "labels": t.get("labels", [])}


def topo(title, t):
    return {"kind": "topology", "title": title, "topo": topo_public(t)}


def run(net, dev, command):
    s = Session(net, dev)
    if net.devices[dev].kind != "pc":
        s.mode = "priv"
    return s.execute(command)


def show(net, dev, command):
    return cli(f"{dev}", f"{dev}# {command}\n{run(net, dev, command).strip(chr(10))}")


def net(t):
    return Network.build(t)


# ------------------------------------------------------------ topology shorthand
def R(x, y, ifs, *cfg):
    return {"kind": "router", "x": x, "y": y, "interfaces": ifs.split(), "config": _cfg(cfg)}


def SW(x, y, ifs, *cfg, l3=False, mac=None):
    d = {"kind": "l3switch" if l3 else "switch", "x": x, "y": y, "interfaces": ifs.split(), "config": _cfg(cfg)}
    if mac:
        d["mac"] = mac
    return d


def PC(x, y, ip=None, gw=None):
    return {"kind": "pc", "x": x, "y": y, "interfaces": ["e0"], "ip": ip, "gw": gw}


def _cfg(cfg):
    return [ln.strip() for c in cfg for ln in c.split(";") if ln.strip()]


def T(devices, links):
    return {"devices": devices, "links": [ln.replace("-", " ").split() if isinstance(ln, str) else ln for ln in links]}


def C(id, desc, kind, weight=1, group="functionality", preserve=False, **kw):
    if isinstance(group, int):  # HSRP / EtherChannel number
        kw["group_"], group = group, "functionality"
    d = {"id": id, "desc": desc, "kind": kind, "weight": weight, "group": group, **kw}
    if kind in ("hsrp", "etherchannel") and "group_" in d:
        d["num"] = d.pop("group_")
    if preserve:
        d["preserve"] = True
    return d


def ref(**devs):
    return [[d, _cfg([c])] for d, c in devs.items()]


def _lab_body(t, objectives, extra=None):
    return {"topology": topo_public(t), "objectives": objectives, **(extra or {})}


def config(d, sk, pg, stem, t, objectives, checks, reference, expl, alt=None):
    return _add("config", d, sk, pg, stem, _lab_body(t, objectives), {"topology": t, "checks": checks, "reference": reference, "alternates": alt or []}, expl,
                verify=("simulator", "Initial state, reference solution and alternates executed in the simulator and graded."))


def trouble(sk, pg, stem, t, objectives, causes, checks, reference, verify, expl, alt=None, mis=None):
    """causes: first entry is the true cause."""
    o, c, m = _choice([causes[0]], causes[1:])
    return _add("troubleshoot", "H", sk, pg, stem, _lab_body(t, objectives, {"causes": o}), {"topology": t, "checks": checks, "reference": reference, "alternates": alt or [], "cause": c[0], "cause_text": causes[0], "misconceptions": m,
                "verify": [{"desc": v[0], "device": v[1], "cmd": v[2], "out": v[3] if len(v) > 3 else None} for v in verify]}, expl, verify=("simulator", "Fault reproduced and reference repair verified in the simulator."))


def lab(sk, pg, stem, t, objectives, checks, reference, verify, docs, expl, alt=None):
    """docs: [(id, question, [accepted])]"""
    fields = [{"id": i, "label": q} for i, q, _ in docs]
    return _add("lab", "H", sk, pg, stem, _lab_body(t, objectives, {"doc_fields": fields}), {"topology": t, "checks": checks, "reference": reference, "alternates": alt or [],
                "verify": [{"desc": v[0], "device": v[1], "cmd": v[2], "out": v[3] if len(v) > 3 else None} for v in verify], "doc": {i: a for i, _, a in docs}}, expl,
                verify=("simulator", "Initial state, reference solution, verification rules and documentation key executed in the simulator."))


def stp_t(sw, links, vlan=1, extra=None):
    """sw: name -> (x, y, priority, mac, 'interfaces'[, extra cfg])."""
    d = {}
    for n, v in sw.items():
        x, y, p, mac, ifs = v[:5]
        d[n] = SW(x, y, ifs, f"spanning-tree vlan {vlan} priority {p}", *(v[5:]), mac=mac)
    for n, pc in (extra or {}).items():
        d[n] = pc
    return T(d, links)


def port(n, dev, ifn, vlan=1):
    from zainsim.netsim.model import parse_ifname
    n.ensure()
    p = n.stp[dev][vlan].ports[parse_ifname(ifn)]
    return p.role


def rootport(n, dev, vlan=1):
    from zainsim.netsim.model import short
    r = n.stp[dev][vlan].root_port
    return short(r).replace("Gi", "G").replace("Fa", "F") if r else "none"


import ipaddress as IP  # noqa: E402


def N(x):
    return IP.ip_network(x, strict=False)


def hosts(x):
    n = N(x)
    return n.num_addresses - 2


def rng(x):
    n = N(x)
    return f"{n.network_address + 1} - {n.broadcast_address - 1}"


def ddc(d, sk, pg, stem, template, blanks, expl, t, dev, checks, pre=None):
    """Dropdown whose completed configuration is executed in the simulator and checked."""
    def ok():
        from zainsim.labs.checks import run_checks
        n = Network.build(t)
        s = Session(n, dev)
        s.mode = "config"
        text = template
        for k, (r, _) in blanks.items():
            text = text.replace("{{" + k + "}}", r)
        for ln in text.splitlines():
            out = s.execute(ln)
            assert not out.startswith("% I") and not out.startswith("% A") or "VLAN does not" in out, (ln, out)
        res = run_checks(n, checks)
        assert all(r["passed"] for r in res), res
        return "sim"
    return dd(d, sk, pg, stem, template, blanks, expl, calc=ok)


def vlsm(block, sizes):
    """Independent VLSM oracle: largest first, no gaps."""
    cur, out = int(N(block).network_address), []
    for s in sizes:
        p = 32
        while 2 ** (32 - p) - 2 < s:
            p -= 1
        cur = -(-cur // 2 ** (32 - p)) * 2 ** (32 - p)
        out.append(f"{IP.ip_address(cur)}/{p}")
        cur += 2 ** (32 - p)
    assert cur <= int(N(block).broadcast_address) + 1
    return out
