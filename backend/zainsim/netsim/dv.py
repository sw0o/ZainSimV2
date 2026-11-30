"""Distance-vector routing for the ZainSim simulator: RIP and EIGRP.

This is a model, not Cisco IOS. Routers exchange advertisements in synchronous
rounds until nothing changes, which gives the steady state the real protocols
reach with triggered updates. Modelled:

RIP   hop count (16 = unreachable), split horizon, version 1/2 send and receive
      rules, auto-summary at classful boundaries, passive interfaces,
      default-information originate, distance, maximum-paths (ECMP).
EIGRP neighbours (same AS, same subnet, not passive), the classic composite
      metric 256 * (10^7 / slowest kbps + total delay / 10 us), feasible distance,
      reported distance, successors, feasible successors (RD < FD), variance,
      maximum-paths, auto-summary (no Null0 route), router ID.

Timers: when a neighbour falls silent while the local interface stays up (for
example its far side is shut behind a switch), the last advertisement from it is
kept until the hold timer (EIGRP, 15 s) or the invalid timer (RIP, 180 s) runs
out. A neighbour that is still talking withdraws routes at once (triggered
update / DUAL reply). RIP holddown and the DUAL active/query state are not modelled.
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field

from .model import Device, Interface, parse_ifname

RIP_TIMERS = {"update": 30, "invalid": 180, "holddown": 180, "flush": 240}
EIGRP_HELLO, EIGRP_HOLD = 5, 15
DELAY_US = {"GigabitEthernet": 10, "TenGigabitEthernet": 10, "FastEthernet": 100, "Ethernet": 1000,
            "Serial": 20000, "Loopback": 5000, "Vlan": 10, "Port-channel": 10}
ZERO = ipaddress.ip_network("0.0.0.0/0")


def classful(net: ipaddress.IPv4Network) -> ipaddress.IPv4Network:
    a = int(net.network_address) >> 24
    p = 8 if a < 128 else 16 if a < 192 else 24
    return net if net.prefixlen <= p else net.supernet(new_prefix=p)


def delay_us(f: Interface) -> int:
    return DELAY_US.get(f.type, 1000)


def composite(m: tuple[int, int]) -> int:
    bw, dly = m
    return 256 * (10 ** 7 // max(bw, 1) + dly // 10)


@dataclass
class DvProc:
    kind: str  # rip | eigrp
    asn: int
    dev: str
    enabled: dict[str, Interface] = field(default_factory=dict)
    passive: set[str] = field(default_factory=set)
    networks: list[str] = field(default_factory=list)
    autosum: bool = False
    version: int | None = None  # RIP: None = send 1, receive 1 and 2
    distance: int = 120
    max_paths: int = 4
    variance: int = 1
    originate: bool = False
    rid: str | None = None

    def sends(self) -> int:
        return self.version or 1

    def accepts(self, v: int) -> bool:
        return self.version is None or self.version == v


@dataclass
class DvEntry:
    metric: object  # RIP: hops; EIGRP: (min bw kbps, total delay us)
    nh: str | None
    lif: str | None
    rd: int = 0  # EIGRP reported distance
    nbr: tuple | None = None


def _wild(addr: str, w: str | None):
    a = ipaddress.IPv4Address(addr)
    if w is None and int(a) == 0:
        return 0, 0xFFFFFFFF  # "network 0.0.0.0" enables every interface
    if w is None:
        c = classful(ipaddress.ip_network(f"{a}/32"))
        return int(c.network_address), int(c.hostmask)
    wi = int(ipaddress.IPv4Address(w))
    if wi >> 31:  # entered as a subnet mask
        wi ^= 0xFFFFFFFF
    return int(a) & ~wi & 0xFFFFFFFF, wi


def parse(d: Device, sp, ifs_up) -> DvProc:
    p = DvProc(sp.kind, sp.asn, d.name, distance=120 if sp.kind == "rip" else 90,
               autosum=sp.kind == "rip")
    nets, pas_default = [], False
    for ln in sp.lines:
        w = ln.split()
        if w[0] == "network" and len(w) >= 2:
            nets.append(_wild(w[1], w[2] if len(w) > 2 and sp.kind == "eigrp" else None))
            p.networks.append(" ".join(w[1:]))
        elif w[0] == "passive-interface" and len(w) == 2:
            if w[1] == "default":
                pas_default = True
            else:
                p.passive.add(parse_ifname(w[1]) or w[1])
        elif ln == "no auto-summary":
            p.autosum = False
        elif ln == "auto-summary":
            p.autosum = True
        elif w[0] == "version" and len(w) == 2:
            p.version = int(w[1])
        elif w[0] == "distance" and len(w) == 2:
            p.distance = int(w[1])
        elif w[0] == "maximum-paths" and len(w) == 2:
            p.max_paths = max(1, int(w[1]))
        elif w[0] == "variance" and len(w) == 2:
            p.variance = max(1, int(w[1]))
        elif ln == "default-information originate":
            p.originate = True
        elif w[:2] == ["eigrp", "router-id"] and len(w) == 3:
            p.rid = w[2]
    if p.kind == "rip" and p.version == 1:
        p.autosum = True
    for f in ifs_up:
        a = int(ipaddress.IPv4Address(f.ip))
        if any(a | wi == n | wi for n, wi in nets):
            p.enabled[f.name] = f
    if pas_default:
        keep = {parse_ifname(x.split()[-1]) for x in sp.lines if x.startswith("no passive-interface ")}
        p.passive = set(p.enabled) - keep
    if p.kind == "eigrp" and not p.rid:
        loops = [ipaddress.ip_address(f.ip) for f in ifs_up if f.type == "Loopback"]
        allv = [ipaddress.ip_address(f.ip) for f in ifs_up]
        p.rid = str(max(loops or allv)) if (loops or allv) else None
    return p


def compute(net, kind: str):
    """Fill net.rip / net.eigrp and return {device: [Route]} for the RIB."""
    from .engine import Route
    procs: dict[str, DvProc] = {}
    for dn, d in net.devices.items():
        if d.kind == "pc" or not d.ip_routing:
            continue
        for sp in d.simple:
            if sp.kind == kind:
                ups = [f for f in d.sorted_ifs() if f.ip and f.proto and not f.switchport]
                procs[dn] = parse(d, sp, ups)
                break  # one RIP process; first EIGRP AS per router
    # adjacencies: A hears B on A.lif from B.oif
    links = []
    for dn, p in procs.items():
        for lif, f in p.enabled.items():
            if f.type == "Loopback":
                continue
            for od, g in net.l3_peers(dn, lif):
                q = procs.get(od)
                if od == dn or q is None or g.name not in q.enabled or f.net != g.net:
                    continue
                if kind == "rip":
                    if g.name in q.passive or not p.accepts(q.sends()):
                        continue
                else:
                    if q.asn != p.asn or lif in p.passive or g.name in q.passive:
                        continue
                links.append((dn, lif, od, g.name, g.ip))
    old_since, old_lost, old_rx = net._old.get("since", {}), net._old.get("lost", {}), net._old.get("rx", {})
    hold = RIP_TIMERS["invalid"] if kind == "rip" else EIGRP_HOLD
    live = set()
    nbrs: dict[str, list[dict]] = {dn: [] for dn in procs}
    for a, lif, b, oif, ip in links:
        key = (kind, a, lif, ip)
        live.add(key)
        net.nbr_since[key] = old_since.get(key, net.now)
        nbrs[a].append({"ip": ip, "if": lif, "dev": b, "since": net.nbr_since[key], "lost": None})
    # silent neighbours: keep their last advertisement until the timer expires
    frozen = {}
    for key, adv in old_rx.items():
        if key[0] != kind or key in live:
            continue
        _, a, lif, ip = key
        p = procs.get(a)
        if p is None or lif not in p.enabled or (kind == "eigrp" and lif in p.passive):
            continue  # local side went down or was removed: routes are withdrawn at once
        if kind == "eigrp" and _goodbye(net, ip, p.asn):
            continue  # IOS EIGRP sends a goodbye when the far side is shut or unconfigured
        lost = old_lost.get(key, net.now)
        if net.now - lost >= hold:
            continue
        net.nbr_lost[key] = lost
        net.nbr_since[key] = old_since.get(key, net.now)
        frozen[key] = adv
        nbrs[a].append({"ip": ip, "if": lif, "dev": None, "since": net.nbr_since[key], "lost": lost})

    def own(dn):
        p, out = procs[dn], {}
        for f in p.enabled.values():
            m = 0 if kind == "rip" else (f.bw_kbps, delay_us(f))
            out[f.net] = [DvEntry(m, None, f.name, 0)]
        if p.originate and kind == "rip":
            out[ZERO] = [DvEntry(0, None, None, 0)]
        return out

    def best(entries):
        if kind == "rip":
            m = min(e.metric for e in entries)
            return [e for e in entries if e.metric == m]
        m = min(composite(e.metric) for e in entries)
        return [e for e in entries if composite(e.metric) == m]

    def advertise(dn, oif, table):
        p, f, out = procs[dn], net.ifc(dn, oif), {}
        for n, entries in table.items():
            bs = best(entries)
            if any(e.lif == oif and e.nh is not None for e in bs):
                continue  # split horizon
            m = bs[0].metric
            if kind == "rip" and m >= 15:
                continue
            an = n
            if p.autosum and n != ZERO and classful(n) != classful(f.net):
                an = classful(n)
            if an in out:
                cur = out[an]
                m = min(cur, m) if kind == "rip" else min(cur, m, key=composite)
            out[an] = m
        return out

    tables = {dn: own(dn) for dn in procs}
    rx: dict[tuple, dict] = {}
    for _ in range(40):
        rx = {}
        for a, lif, b, oif, ip in links:
            rx[(kind, a, lif, ip)] = advertise(b, oif, tables[b])
        rx.update(frozen)
        new = {}
        for dn in procs:
            t = own(dn)
            for (k, a, lif, ip), adv in rx.items():
                if a != dn:
                    continue
                f = net.ifc(dn, lif)
                for n, m in adv.items():
                    if any(e.nh is None for e in t.get(n, [])):
                        continue  # connected (or originated here) wins
                    if kind == "rip":
                        e = DvEntry(m + 1, ip, lif, m)
                        if e.metric > 15:
                            continue
                    else:
                        e = DvEntry((min(m[0], f.bw_kbps), m[1] + delay_us(f)), ip, lif, composite(m))
                    t.setdefault(n, []).append(e)
            new[dn] = t
        same = {dn: {n: sorted((str(e.metric), e.nh or "") for e in es) for n, es in t.items()} for dn, t in new.items()} == \
               {dn: {n: sorted((str(e.metric), e.nh or "") for e in es) for n, es in t.items()} for dn, t in tables.items()}
        tables = new
        if same:
            break
    net.dv_rx.update(rx)
    routes: dict[str, list] = {}
    info = {}
    for dn, p in procs.items():
        rs, topo = [], {}
        for n, entries in tables[dn].items():
            if any(e.nh is None for e in entries):
                if kind == "eigrp" and n != ZERO:
                    topo[n] = {"fd": composite(entries[0].metric), "succ": entries[:1], "fs": [], "connected": True}
                continue
            if kind == "rip":
                m = min(e.metric for e in entries)
                use = sorted([e for e in entries if e.metric == m], key=_ipkey)[:p.max_paths]
                code = "R*" if n == ZERO else "R"
                rs.append(Route(code, n, p.distance, m, [(e.nh, e.lif) for e in use], since=_since(net, kind, dn, use)))
            else:
                fd = min(composite(e.metric) for e in entries)
                succ = sorted([e for e in entries if composite(e.metric) == fd], key=_ipkey)
                fs = sorted([e for e in entries if composite(e.metric) != fd and e.rd < fd], key=lambda e: composite(e.metric))
                use = succ + ([e for e in fs if composite(e.metric) <= p.variance * fd] if p.variance > 1 else [])
                use = use[:p.max_paths]
                topo[n] = {"fd": fd, "succ": succ, "fs": fs, "connected": False}
                rs.append(Route("D", n, p.distance, fd, [(e.nh, e.lif) for e in use], since=_since(net, kind, dn, use)))
        routes[dn] = rs
        info[dn] = {"proc": p, "nbrs": sorted(nbrs[dn], key=lambda x: (x["since"], x["ip"])), "topo": topo,
                    "sources": sorted({e.nh for es in tables[dn].values() for e in es if e.nh})}
    setattr(net, kind, info)
    return routes


def _goodbye(net, ip, asn) -> bool:
    for d in net.devices.values():
        for f in d.interfaces.values():
            if f.ip == ip:
                sp = next((x for x in d.simple if x.kind == "eigrp" and x.asn == asn), None)
                if f.shutdown or sp is None:
                    return True
                ups = [g for g in d.sorted_ifs() if g.ip and not g.switchport]
                q = parse(d, sp, ups)
                return f.name not in q.enabled or f.name in q.passive
    return True


def _ipkey(e):
    return int(ipaddress.IPv4Address(e.nh))


def _since(net, kind, dn, entries):
    s = [net.nbr_since.get((kind, dn, e.lif, e.nh)) for e in entries]
    s = [x for x in s if x is not None]
    return max(s) if s else net.now
