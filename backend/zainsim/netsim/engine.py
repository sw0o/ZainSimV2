"""Deterministic convergence and packet-forwarding engine."""
from __future__ import annotations

import copy
import heapq
import ipaddress
from collections import defaultdict, deque
from dataclasses import dataclass, field

from .dv import compute as compute_dv
from .model import Device, Interface, OspfProcess, if_type, parse_ifname

STP_COST = [(10000, 2), (1000, 4), (100, 19), (10, 100)]
SETTLE = 900  # seconds: longer than any timer ZainSim models (RIP invalid 180 s, STP 50 s)


@dataclass
class Route:
    code: str
    net: ipaddress.IPv4Network
    ad: int
    metric: int
    hops: list[tuple[str | None, str]]  # (next-hop, out-interface)
    local: bool = False
    since: float | None = None  # simulated time the route was learned (dynamic routes)


@dataclass
class StpPort:
    role: str
    state: str
    cost: int
    port_id: tuple[int, int]
    root_cost: int = 0


@dataclass
class StpVlan:
    root_prio: int
    root_mac: str
    root_dev: str
    root_cost: int
    root_port: str | None
    bid: tuple[int, str]
    ports: dict[str, StpPort] = field(default_factory=dict)
    timers: tuple[int, int, int] = (2, 20, 15)  # hello, max age, forward delay (from the root)


@dataclass
class OspfNbr:
    dev: str
    rid: str
    ip: str
    priority: int
    local_if: str
    remote_if: str
    state: str = "FULL"
    role: str = "-"  # neighbour's role
    routes: bool = True
    lost: float | None = None  # simulated time hellos stopped (dead timer running)


class Network:
    def __init__(self):
        self.devices: dict[str, Device] = {}
        self.links: list[tuple[str, str, str, str]] = []
        self.dce: set[tuple[str, str]] = set()
        self.dirty = True
        self.hsrp_state: dict[tuple[str, str, int], str] = {}
        self.hsrp_peer: dict[tuple[str, str, int], tuple] = {}
        self.dr_role: dict[tuple[str, str], str] = {}
        self.ospf_nbrs: dict[str, list[OspfNbr]] = {}
        self.stp: dict[str, dict[int, StpVlan]] = {}
        self.rib: dict[str, list[Route]] = {}
        self.adj: dict = {}
        self.comp: dict = {}
        self.arp_wait = True
        # simulated clock (seconds). Timers run against it; the lab provider advances it
        # with real elapsed time, and settle() fast-forwards to steady state.
        self.now = 0.0
        self.stp_track: dict[tuple[str, int, str], tuple[str, float]] = {}
        self.stp_rp: dict[tuple[str, int], str | None] = {}
        self.nbr_since: dict[tuple, float] = {}
        self.nbr_lost: dict[tuple, float] = {}
        self.dv_rx: dict[tuple, dict] = {}
        self.rip: dict = {}
        self.eigrp: dict = {}
        self.ospf_en: dict = {}
        self._old: dict = {}

    # ---------- construction ----------
    @classmethod
    def build(cls, topo: dict) -> "Network":
        from .cli import Session
        net = cls()
        for n, (name, d) in enumerate(topo["devices"].items()):
            mac = d.get("mac") or f"0c{n + 1:02x}.{0xA1 + n:02x}00.0100"
            ifs = [parse_ifname(x) for x in d["interfaces"]]
            net.devices[name] = Device(name, d["kind"], mac, ifs, d.get("needs_encap", False))
        for a, ai, b, bi in topo.get("links", []):
            ai, bi = parse_ifname(ai), parse_ifname(bi)
            assert ai in net.devices[a].interfaces and bi in net.devices[b].interfaces, (a, ai, b, bi)
            net.links.append((a, ai, b, bi))
            if if_type(ai) == "Serial":
                net.dce.add((a, ai))
        for name, d in topo["devices"].items():
            dev = net.devices[name]
            if dev.kind == "pc":
                f = next(iter(dev.interfaces.values()))
                if d.get("ip"):
                    f.ip, p = d["ip"].split("/")
                    f.plen = int(p)
                dev.default_gateway = d.get("gw")
                continue
            s = Session(net, name, quiet=True)
            s.mode = "config"
            for line in d.get("config", []):
                out = s.execute(line)
                if "%" in out and "Warning" not in out and not out.startswith("%Port"):
                    raise ValueError(f"{name}: {line!r}: {out}")
        net.converge()
        net.settle()
        for dev in net.devices.values():
            if dev.kind != "pc":
                from .show import running_config
                dev.startup = running_config(dev)
        return net

    def clone(self) -> "Network":
        return copy.deepcopy(self)

    # ---------- physical ----------
    def peer(self, dev: str, ifn: str):
        for a, ai, b, bi in self.links:
            if (a, ai) == (dev, ifn):
                return b, bi
            if (b, bi) == (dev, ifn):
                return a, ai
        return None

    def ifc(self, dev: str, ifn: str) -> Interface:
        return self.devices[dev].interfaces[ifn]

    def _phys(self):
        for d in self.devices.values():
            for f in d.interfaces.values():
                f.link = f.proto = False
                f.bundle = ""
                f.inconsistent = set()
                f.oper_mode = "down"
        for a, ai, b, bi in self.links:
            fa, fb = self.ifc(a, ai), self.ifc(b, bi)
            if fa.shutdown or fb.shutdown or fa.err_disabled or fb.err_disabled:
                continue
            if fa.speed.isdigit() and fb.speed.isdigit() and fa.speed != fb.speed:
                continue
            fa.link = fb.link = True
            ok = True
            if fa.type == "Serial":
                dce = fa if (a, ai) in self.dce else fb
                ok = fa.wan_encap == fb.wan_encap and dce.clock_rate is not None
            fa.proto = fb.proto = ok

    # ---------- etherchannel ----------
    def _bundles(self):
        compat = {("active", "active"), ("active", "passive"), ("passive", "active"),
                  ("desirable", "desirable"), ("desirable", "auto"), ("auto", "desirable"), ("on", "on")}
        for dn, d in self.devices.items():
            for f in d.interfaces.values():
                if not f.channel or not f.is_phys:
                    continue
                po = d.interfaces.get(f"Port-channel{f.channel[0]}")
                if not f.link or po is None or po.shutdown:
                    f.bundle = "D"
                    continue
                if not self._member_ok(d, f, po):
                    f.bundle = "s"
                    continue
                pr = self.peer(dn, f.name)
                g = self.ifc(*pr)
                if not g.channel:
                    f.bundle = "s" if f.channel[1] == "on" else "I"
                elif (f.channel[1], g.channel[1]) not in compat:
                    f.bundle = "s" if "on" in (f.channel[1], g.channel[1]) else "I"
                else:
                    f.bundle = "?"
        # both ends must be candidates, and all members must land on the same remote group
        for dn, d in self.devices.items():
            for f in d.interfaces.values():
                if f.bundle == "?":
                    g = self.ifc(*self.peer(dn, f.name))
                    if g.bundle not in ("?", "P"):
                        f.bundle = "s"
            groups = defaultdict(list)
            for f in d.interfaces.values():
                if f.bundle == "?":
                    pd, pi = self.peer(dn, f.name)
                    groups[f.channel[0]].append((f, (pd, self.ifc(pd, pi).channel[0])))
            for members in groups.values():
                first = members[0][1]
                for f, remote in members:
                    f.bundle = "P" if remote == first else "s"
        for dn, d in self.devices.items():
            for f in d.interfaces.values():
                if f.bundle == "P" and self.ifc(*self.peer(dn, f.name)).bundle != "P":
                    f.bundle = "s"
                if f.bundle == "s":
                    f.proto = False
            for po in d.interfaces.values():
                if po.type == "Port-channel" and not po.shutdown:
                    po.link = po.proto = any(m.bundle == "P" for m in self.members(d, po))

    @staticmethod
    def members(d: Device, po: Interface):
        n = int(po.name[len("Port-channel"):])
        return [f for f in d.sorted_ifs() if f.channel and f.channel[0] == n]

    def _member_ok(self, d: Device, f: Interface, po: Interface) -> bool:
        if f.switchport != po.switchport:
            return False
        ref = [m for m in self.members(d, po) if m.link]
        if ref and (f.speed, f.duplex) != (ref[0].speed, ref[0].duplex):
            return False
        if not f.switchport:
            return True
        if f.mode != po.mode:
            return False
        if f.mode == "access":
            return f.access_vlan == po.access_vlan
        return f.allowed == po.allowed and f.native == po.native

    # ---------- logical links ----------
    def logical_links(self):
        seen, out = set(), []
        for a, ai, b, bi in self.links:
            fa, fb = self.ifc(a, ai), self.ifc(b, bi)
            if not (fa.proto and fb.proto):
                continue
            if fa.bundle == "P":
                pa = self.devices[a].interfaces[f"Port-channel{fa.channel[0]}"]
                pb = self.devices[b].interfaces[f"Port-channel{fb.channel[0]}"]
                key = (a, pa.name, b, pb.name)
                if key in seen:
                    continue
                seen.add(key)
                fa, fb = pa, pb
            out.append((a, fa, b, fb))
        return out

    def _oper(self):
        for d in self.devices.values():
            for f in d.interfaces.values():
                if f.proto and not f.switchport:
                    f.oper_mode = "routed"
        for a, fa, b, fb in self.logical_links():
            for (f, g) in ((fa, fb), (fb, fa)):
                if f.switchport:
                    f.oper_mode = self._dtp(f, g)

    @staticmethod
    def _dtp(f: Interface, g: Interface) -> str:
        if f.mode in ("access", "trunk"):
            return f.mode
        if not g.switchport or g.nonegotiate or g.mode == "access":
            return "access"
        if f.mode == "dynamic desirable":
            return "trunk"
        return "trunk" if g.mode in ("trunk", "dynamic desirable") else "access"

    # ---------- VLAN tagging map ----------
    def _tags(self, dev: str, f: Interface, stp=True) -> dict:
        """tag (None == untagged) -> node"""
        d, out = self.devices[dev], {}
        if not f.switchport:
            subs = [s for s in d.interfaces.values()
                    if s.name.startswith(f.name + ".") and s.dot1q and not s.shutdown]
            out[None] = ("l3", dev, f.name)
            for s in subs:
                out[None if s.dot1q_native else s.dot1q] = ("l3", dev, s.name)
            return out
        vl = [f.access_vlan] if f.oper_mode == "access" else \
            [v for v in d.vlans if f.allows(v)] if f.oper_mode == "trunk" else []
        for v in vl:
            if v not in d.vlans or d.vlans[v].shutdown:
                continue
            if stp and not self._forwarding(dev, f, v):
                continue
            tag = None if f.oper_mode == "access" or v == f.native else v
            out[tag] = ("sw", dev, v)
        return out

    def _forwarding(self, dev, f, v) -> bool:
        if v in f.inconsistent:
            return False
        s = self.stp.get(dev, {}).get(v)
        if s is None or f.name not in s.ports:
            return True
        return s.ports[f.name].state == "FWD"

    # ---------- STP ----------
    def stp_cost(self, d: Device, f: Interface, v: int) -> int:
        if v in f.stp_cost or 0 in f.stp_cost:
            return f.stp_cost.get(v, f.stp_cost.get(0))
        if f.type == "Port-channel":
            bw = sum(m.bw_kbps for m in self.members(d, f) if m.bundle == "P") // 1000
            for lim, c in [(20000, 1), (10000, 2), (2000, 3), (1000, 4), (800, 5), (400, 7), (300, 8), (200, 12), (100, 19)]:
                if bw >= lim:
                    return c
            return 100
        bw = f.bw_kbps // 1000 if not f.bandwidth else IF_SPEED(f)
        for lim, c in STP_COST:
            if bw >= lim:
                return c
        return 100

    def eff_portfast(self, d, f):
        return f.portfast or (d.portfast_default and f.oper_mode == "access")

    def eff_bpduguard(self, d, f):
        return f.bpduguard or (d.bpduguard_default and self.eff_portfast(d, f))

    def _stp(self) -> bool:
        """Compute STP. Returns True when a port was err-disabled (caller must restart)."""
        self.stp = {}
        self.stp_track, self.stp_rp = {}, {}
        links = self.logical_links()
        for a, fa, b, fb in links:
            for dn, f, od, g in ((a, fa, b, fb), (b, fb, a, fa)):
                d, o = self.devices[dn], self.devices[od]
                if f.switchport and g.switchport and o.is_switch and self.eff_bpduguard(d, f):
                    f.err_disabled = "bpduguard"
                    return True
            if fa.switchport and fb.switchport and fa.oper_mode == fb.oper_mode == "trunk" and fa.native != fb.native:
                fa.inconsistent |= {fa.native, fb.native}
                fb.inconsistent |= {fa.native, fb.native}
            if fa.switchport and fb.switchport and {fa.oper_mode, fb.oper_mode} == {"trunk", "access"}:
                for f in (fa, fb):  # PVST+ type-inconsistent: a trunk facing an access port is blocked
                    f.inconsistent |= {f.native if f.oper_mode == "trunk" else f.access_vlan}
        vids = {v for d in self.devices.values() if d.is_switch for v in d.vlans}
        for v in sorted(vids):
            sw = [n for n, d in self.devices.items() if d.is_switch and v in d.vlans
                  and not d.vlans[v].shutdown and v not in d.stp_disabled]
            if not sw:
                continue
            edges = []
            ports = {n: [] for n in sw}
            for a, fa, b, fb in links:
                ta = self._tags(a, fa, stp=False) if fa.switchport else {}
                tb = self._tags(b, fb, stp=False) if fb.switchport else {}
                for n, f, t in ((a, fa, ta), (b, fb, tb)):
                    if n in sw and ("sw", n, v) in t.values():
                        ports[n].append(f)
                if a in sw and b in sw and v not in fa.inconsistent:
                    for tag, node in ta.items():
                        if node[2] == v and tb.get(tag, (0, 0, 0))[2] == v:
                            edges.append((a, fa, b, fb))
            self._stp_vlan(v, sw, edges, ports)
        return False

    def _stp_vlan(self, v, sw, edges, ports):
        bid = {n: (self.devices[n].bridge_prio(v), self.devices[n].base_mac) for n in sw}
        nb = defaultdict(list)
        for a, fa, b, fb in edges:
            nb[a].append((fa, b, fb))
            nb[b].append((fb, a, fa))
        todo = set(sw)
        while todo:
            start = min(todo)
            comp, q = {start}, deque([start])
            while q:
                x = q.popleft()
                for _, y, _ in nb[x]:
                    if y not in comp:
                        comp.add(y)
                        q.append(y)
            todo -= comp
            root = min(comp, key=lambda n: bid[n])
            dist = {root: 0}
            pq = [(0, root)]
            while pq:
                c, x = heapq.heappop(pq)
                if c > dist[x]:
                    continue
                for _, y, fy in nb[x]:
                    nc = c + self.stp_cost(self.devices[y], fy, v)
                    if nc < dist.get(y, 1 << 60):
                        dist[y] = nc
                        heapq.heappush(pq, (nc, y))
            rd = self.devices[root]
            fwd_delay, max_age = rd.stp_fwd.get(v, 15), rd.stp_maxage.get(v, 20)
            rp = {}
            for n in comp - {root}:
                d = self.devices[n]
                best = min(nb[n], key=lambda e: (dist[e[1]] + self.stp_cost(d, e[0], v), bid[e[1]],
                                                 self.devices[e[1]].port_id(e[2], v), d.port_id(e[0], v)))
                rp[n] = best[0].name
            for n in comp:
                d = self.devices[n]
                sv = StpVlan(bid[root][0], bid[root][1], root, dist[n], rp.get(n), bid[n])
                for f in ports[n]:
                    role = "Desg"
                    for e in nb[n]:
                        if e[0] is f:
                            o = e[1]
                            mine = (dist[n], bid[n], d.port_id(f, v))
                            theirs = (dist[o], bid[o], self.devices[o].port_id(e[2], v))
                            role = "Desg" if mine < theirs else "Altn"
                    if rp.get(n) == f.name:
                        role = "Root"
                    state = "BLK" if role == "Altn" else "FWD"
                    if v in f.inconsistent:
                        role, state = "Desg", "BKN"
                    elif state == "FWD":
                        state = self._stp_timer(n, d, f, v, fwd_delay, max_age, role)
                    else:
                        self.stp_track[(n, v, f.name)] = ("BLK", self.now)
                    sv.ports[f.name] = StpPort(role, state, self.stp_cost(d, f, v), d.port_id(f, v))
                sv.timers = (rd.stp_hello.get(v, 2), max_age, fwd_delay)
                self.stp_rp[(n, v)] = rp.get(n)
                self.stp.setdefault(n, {})[v] = sv

    def _stp_timer(self, n, d, f, v, fwd_delay, max_age, role) -> str:
        """802.1D port states over time for a port whose steady-state role forwards.
        Edge (PortFast) ports and Rapid PVST+ point-to-point ports forward at once.
        Other ports pass Listening (forward delay) and Learning (forward delay).
        A blocked port that must take over after an indirect failure (its own root
        port is still up) first waits Max Age for the stored BPDU to expire."""
        key = (n, v, f.name)
        prev = self._old.get("stp", {}).get(key)
        if self.eff_portfast(d, f) or d.stp_mode == "rapid-pvst":
            self.stp_track[key] = ("FWD", float("-inf"))
            return "FWD"
        if prev and prev[0] == "FWD":
            since = prev[1]
        else:
            since = self.now
            old_rp = self._old.get("rp", {}).get((n, v))
            if prev and prev[0] == "BLK" and old_rp and old_rp != f.name and self.ifc(n, old_rp).proto:
                since = self.now + max_age
        self.stp_track[key] = ("FWD", since)
        age = self.now - since
        return "BLK" if age < 0 else "LIS" if age < fwd_delay else "LRN" if age < 2 * fwd_delay else "FWD"

    # ---------- L3 interface state ----------
    def _l3_state(self):
        for dn, d in self.devices.items():
            for f in d.interfaces.values():
                if f.type == "Loopback":
                    f.link = f.proto = not f.shutdown
                elif "." in f.name:
                    p = d.interfaces[f.name.split(".")[0]]
                    f.link = p.link and not p.shutdown and not f.shutdown
                    f.proto = p.proto and f.link
                    f.oper_mode = "routed"
                elif f.type == "Vlan":
                    vid = int(f.name[4:])
                    v = d.vlans.get(vid)
                    up = False
                    if v and not v.shutdown and not f.shutdown:
                        for p in d.interfaces.values():
                            if p.switchport and p.proto and p.oper_mode in ("access", "trunk") and not p.bundle:
                                if ("sw", dn, vid) in self._tags(dn, p).values():
                                    up = True
                    f.link = v is not None and not v.shutdown and not f.shutdown
                    f.proto = up
                    f.link = f.link and up
                    f.oper_mode = "routed"

    def _domains(self):
        adj = defaultdict(dict)

        def edge(x, y, px, py):
            adj[x][y] = (px, py)
            adj[y][x] = (py, px)
        for dn, d in self.devices.items():
            if d.is_switch:
                for f in d.interfaces.values():
                    if f.type == "Vlan" and f.proto and int(f.name[4:]) in d.vlans:
                        edge(("l3", dn, f.name), ("sw", dn, int(f.name[4:])), f.name, "CPU")
        for a, fa, b, fb in self.logical_links():
            ta, tb = self._tags(a, fa), self._tags(b, fb)
            for tag, x in ta.items():
                if tag in tb:
                    edge(x, tb[tag], fa.name, fb.name)
        self.adj = adj
        comp, n = {}, 0
        for s in list(adj):
            if s in comp:
                continue
            n += 1
            q = deque([s])
            comp[s] = n
            while q:
                x = q.popleft()
                for y in adj[x]:
                    if y not in comp:
                        comp[y] = n
                        q.append(y)
        self.comp = comp

    def l3_peers(self, dev, ifn):
        c = self.comp.get(("l3", dev, ifn))
        if c is None:
            return []
        out = []
        for node, k in self.comp.items():
            if k == c and node[0] == "l3" and node != ("l3", dev, ifn):
                f = self.ifc(node[1], node[2])
                if f.ip and f.proto:
                    out.append((node[1], f))
        return sorted(out, key=lambda x: (x[0], x[1].name))

    # ---------- HSRP ----------
    def _hsrp(self):
        new = {}
        self.hsrp_peer = {}
        groups = defaultdict(list)
        for dn, d in self.devices.items():
            for f in d.interfaces.values():
                for g, h in f.hsrp.items():
                    key = (dn, f.name, g)
                    if not (f.proto and f.ip and h.vip) or ipaddress.ip_address(h.vip) not in f.net:
                        new[key] = "Init"
                        continue
                    c = self.comp.get(("l3", dn, f.name), ("solo", dn, f.name))
                    groups[(c, g, f.hsrp_version, h.vip)].append((h.priority, ipaddress.ip_address(f.ip), dn, f.name, h))
        for (c, g, ver, vip), ms in groups.items():
            ms.sort(key=lambda m: (m[0], m[1]), reverse=True)
            prev = [m for m in ms if self.hsrp_state.get((m[2], m[3], g)) == "Active"]
            act = prev[0] if prev else ms[0]
            if act is not ms[0] and ms[0][4].preempt and ms[0][0] > act[0]:
                act = ms[0]
            rest = [m for m in ms if m is not act]
            for m in ms:
                st = "Active" if m is act else "Standby" if m is rest[0] else "Listen"
                new[(m[2], m[3], g)] = st
                self.hsrp_peer[(m[2], m[3], g)] = (act, rest[0] if rest else None)
        self.hsrp_state = new

    @staticmethod
    def hsrp_mac(ver, g):
        return f"0000.0c9f.f{g:03x}" if ver == 2 else f"0000.0c07.ac{g:02x}"

    # ---------- OSPF ----------
    def ospf_ifs(self, dn) -> dict[str, tuple[OspfProcess, int]]:
        d, out = self.devices[dn], {}
        for p in d.ospf.values():
            if p.shutdown:
                continue
            for f in d.interfaces.values():
                if not f.ip or not f.proto:
                    continue
                if f.ospf_area and f.ospf_area[0] == p.pid:
                    out.setdefault(f.name, (p, f.ospf_area[1]))
                    continue
                best = None
                for addr, wc, area in p.networks:
                    w = int(ipaddress.IPv4Address(wc))
                    if int(ipaddress.IPv4Address(f.ip)) | w == int(ipaddress.IPv4Address(addr)) | w:
                        if best is None or bin(w).count("1") < best[0]:
                            best = (bin(w).count("1"), area)
                if best:
                    out.setdefault(f.name, (p, best[1]))
        return out

    def pick_rid(self, d: Device, p: OspfProcess):
        if p.router_id:
            return p.router_id
        for pool in ([f for f in d.interfaces.values() if f.type == "Loopback"],
                     [f for f in d.interfaces.values() if f.type != "Loopback"]):
            ips = [ipaddress.ip_address(f.ip) for f in pool if f.ip and f.proto]
            if ips:
                return str(max(ips))
        return None

    @staticmethod
    def ospf_net(f: Interface) -> str:
        if f.ospf_net:
            return f.ospf_net
        return "LOOPBACK" if f.type == "Loopback" else "POINT_TO_POINT" if f.type == "Serial" else "BROADCAST"

    @staticmethod
    def ospf_timers(f: Interface):
        h = f.ospf_hello or 10
        return h, f.ospf_dead or 4 * h

    @staticmethod
    def ospf_cost(p: OspfProcess, f: Interface) -> int:
        if f.ospf_cost:
            return f.ospf_cost
        if f.type == "Loopback":
            return 1
        return max(1, int(p.ref_bw * 1000 // f.bw_kbps))

    def _ospf(self):
        en = {}
        for dn, d in self.devices.items():
            if d.kind == "pc" or (d.is_switch and not d.ip_routing):
                en[dn] = {}
                continue
            for p in d.ospf.values():
                if not p.active_rid:
                    p.active_rid = self.pick_rid(d, p)
            en[dn] = {k: v for k, v in self.ospf_ifs(dn).items() if v[0].active_rid}
        self.ospf_en = en
        nbrs: dict[str, list[OspfNbr]] = {dn: [] for dn in self.devices}
        for dn, ifs in en.items():
            for ifn, (p, area) in ifs.items():
                f = self.ifc(dn, ifn)
                if p.is_passive(ifn) or f.type == "Loopback":
                    continue
                for od, g in self.l3_peers(dn, ifn):
                    if od == dn or g.name not in en.get(od, {}):
                        continue
                    q, oarea = en[od][g.name]
                    if q.is_passive(g.name) or area != oarea or f.net != g.net:
                        continue
                    if self.ospf_timers(f) != self.ospf_timers(g) or p.active_rid == q.active_rid:
                        continue
                    n = OspfNbr(od, q.active_rid, g.ip, g.ospf_priority, ifn, g.name)
                    if f.mtu != g.mtu:
                        n.state, n.routes = "EXSTART", False
                    elif self.ospf_net(f) != self.ospf_net(g):
                        n.routes = False
                    nbrs[dn].append(n)
        self._ospf_timers(en, nbrs)
        # DR / BDR
        roles = {}
        for dn, ifs in en.items():
            for ifn, (p, area) in ifs.items():
                f = self.ifc(dn, ifn)
                if self.ospf_net(f) != "BROADCAST" or (dn, ifn) in roles:
                    continue
                seg = [(dn, ifn)] + [(n.dev, n.remote_if) for n in nbrs[dn]
                                     if n.local_if == ifn and n.lost is None and self.ospf_net(self.ifc(n.dev, n.remote_if)) == "BROADCAST"]

                def rank(x):
                    return (self.ifc(*x).ospf_priority, int(ipaddress.IPv4Address(en[x[0]][x[1]][0].active_rid)))
                elig = sorted([s for s in seg if self.ifc(*s).ospf_priority > 0], key=rank, reverse=True)
                dr = [s for s in elig if self.dr_role.get(s) == "DR"]
                bdr = [s for s in elig if self.dr_role.get(s) == "BDR"]
                dr = dr[0] if dr else None
                bdr = bdr[0] if bdr else None
                if not dr:
                    dr, bdr = (bdr, None) if bdr else (elig[0] if elig else None, None)
                if not bdr:
                    rest = [s for s in elig if s != dr]
                    bdr = rest[0] if rest else None
                for s in seg:
                    roles[s] = "DR" if s == dr else "BDR" if s == bdr else "DROTHER"
        self.dr_role = roles
        for dn, ns in nbrs.items():
            for n in ns:
                f, g = self.ifc(dn, n.local_if), self.ifc(n.dev, n.remote_if)
                if self.ospf_net(g) == "BROADCAST" and n.lost is None:
                    n.role = roles.get((n.dev, n.remote_if), "DROTHER")
                if n.lost is None and self.ospf_net(f) == self.ospf_net(g) == "BROADCAST":
                    mine = roles.get((dn, n.local_if), "DROTHER")
                    if mine == n.role == "DROTHER" and n.state == "FULL":
                        n.state = "2WAY"
        self.ospf_nbrs = nbrs

    # adjacency formation after first hello (seconds): INIT, then EXSTART/EXCHANGE, LOADING, FULL
    OSPF_FORM = ((2, "INIT"), (4, "EXSTART"), (6, "LOADING"))

    def _ospf_timers(self, en, nbrs):
        """Neighbour states over time. A new adjacency passes INIT, EXSTART and LOADING
        before FULL and carries routes only when FULL. A neighbour that falls silent
        while the local interface stays up is kept until the dead interval expires."""
        old_since, old_lost = self._old.get("since", {}), self._old.get("lost", {})
        live = set()
        for dn, ns in nbrs.items():
            for n in ns:
                key = ("ospf", dn, n.local_if, n.rid)
                live.add(key)
                since = self.nbr_since[key] = old_since.get(key, self.now)
                age = self.now - since
                if n.state == "FULL":
                    for lim, st in self.OSPF_FORM:
                        if age < lim:
                            n.state, n.routes = st, False
                            break
        for dn, ns in self._old.get("ospf", {}).items():
            for n in ns:
                key = ("ospf", dn, n.local_if, n.rid)
                if key in live or dn not in en or n.local_if not in en[dn]:
                    continue
                p = en[dn][n.local_if][0]
                if p.is_passive(n.local_if) or n.state not in ("FULL", "2WAY"):
                    continue
                lost = old_lost.get(key, self.now)
                if self.now - lost >= self.ospf_timers(self.ifc(dn, n.local_if))[1]:
                    continue
                self.nbr_lost[key] = lost
                self.nbr_since[key] = old_since.get(key, self.now)
                n = copy.copy(n)
                n.lost = lost
                nbrs[dn].append(n)

    def _spf(self, src: str, originators: dict[str, int]):
        """Return {net: (cost, {(nh, if)}, code)} for src."""
        en = self.ospf_en
        dist = {src: 0}
        hops: dict[str, set] = {src: set()}
        pq = [(0, src)]
        done = set()
        while pq:
            c, x = heapq.heappop(pq)
            if x in done:
                continue
            done.add(x)
            for n in self.ospf_nbrs.get(x, []):
                if not n.routes or n.state not in ("FULL", "2WAY"):
                    continue
                if n.state == "2WAY":
                    seg = [m.role for m in self.ospf_nbrs[x] if m.local_if == n.local_if]
                    if "DR" not in seg:
                        continue
                p, _ = en[x][n.local_if]
                nc = c + self.ospf_cost(p, self.ifc(x, n.local_if))
                fh = {(n.ip, n.local_if)} if x == src else hops[x]
                if nc < dist.get(n.dev, 1 << 60):
                    dist[n.dev], hops[n.dev] = nc, set(fh)
                    heapq.heappush(pq, (nc, n.dev))
                elif nc == dist.get(n.dev):
                    hops[n.dev] |= fh
        out = {}
        mine = {self.ifc(src, i).net for i in en[src]}
        for dn in dist:
            for ifn, (p, _) in en[dn].items():
                f = self.ifc(dn, ifn)
                net = f.net
                if self.ospf_net(f) == "LOOPBACK":
                    net = ipaddress.ip_network(f"{f.ip}/32")
                if dn == src or net in mine:
                    continue
                c = dist[dn] + self.ospf_cost(p, f)
                if net not in out or c < out[net][0]:
                    out[net] = (c, set(hops[dn]), "O")
                elif c == out[net][0]:
                    out[net][1].update(hops[dn])
        z = ipaddress.ip_network("0.0.0.0/0")
        cand = [(dist[o], o) for o in originators if o in dist and o != src]
        if cand:
            m = min(cand)[0]
            h = set()
            for c, o in cand:
                if c == m:
                    h |= hops[o]
            out[z] = (1, h, "O*E2")
        return out

    # ---------- RIB ----------
    def _ribs(self):
        base = {dn: self._static_rib(dn, []) for dn in self.devices}
        z = ipaddress.ip_network("0.0.0.0/0")
        orig = {}
        for dn, d in self.devices.items():
            for p in d.ospf.values():
                if p.default_originate and not p.shutdown and self.ospf_en.get(dn):
                    if p.default_originate == "always" or any(r.net == z for r in base[dn]):
                        orig[dn] = 1
        self.rib = {}
        dv = (compute_dv(self, "rip"), compute_dv(self, "eigrp"))
        for dn, d in self.devices.items():
            ospf = []
            if self.ospf_en.get(dn):
                p = next(iter(self.ospf_en[dn].values()))[0]
                for net, (c, h, code) in self._spf(dn, orig).items():
                    ospf.append(Route(code, net, p.distance, c, sorted(h)[:p.max_paths]))
            self.rib[dn] = self._static_rib(dn, ospf + dv[0].get(dn, []) + dv[1].get(dn, []))

    def _static_rib(self, dn, dynamic) -> list[Route]:
        d = self.devices[dn]
        out = []
        for f in d.sorted_ifs():
            if f.ip and f.proto and not f.switchport:
                out.append(Route("C", f.net, 0, 0, [(None, f.name)]))
                if f.plen < 32:
                    out.append(Route("L", ipaddress.ip_network(f"{f.ip}/32"), 0, 0, [(None, f.name)], True))
        if d.kind == "pc" or not d.ip_routing:
            return out
        best = {r.net: r for r in out if r.code == "C"}
        for r in dynamic:
            if r.net not in best or r.ad < best[r.net].ad:
                best[r.net] = r
        pend = sorted(d.static, key=lambda s: s.ad)
        for _ in range(6):
            changed = False
            for s in pend:
                if s.exit_if:
                    e = d.interfaces.get(s.exit_if)
                    valid = bool(e and e.proto)
                    hop = (s.next_hop, s.exit_if)
                else:
                    r = self._lpm([x for x in best.values() if x.net.prefixlen > 0 or x.code == "C"], s.next_hop)
                    valid = r is not None and not (r.code == "S" and r.net == s.net)
                    hop = (s.next_hop, r.hops[0][1]) if valid else None
                    if valid and any(f.ip == s.next_hop for f in d.interfaces.values()):
                        valid = False
                if not valid:
                    continue
                cur = best.get(s.net)
                if cur is None or s.ad < cur.ad:
                    best[s.net] = Route("S", s.net, s.ad, 0, [hop])
                    changed = True
                elif cur.code == "S" and cur.ad == s.ad and hop not in cur.hops:
                    cur.hops.append(hop)
                    changed = True
            if not changed:
                break
        return list(best.values()) + [r for r in out if r.code == "L"]

    @staticmethod
    def _lpm(routes, ip):
        a = ipaddress.ip_address(ip)
        best = None
        for r in routes:
            if a in r.net and (best is None or r.net.prefixlen > best.net.prefixlen):
                best = r
        return best

    def lookup(self, dn, ip) -> Route | None:
        return self._lpm(self.rib.get(dn, []), ip)

    # ---------- convergence ----------
    def advance(self, seconds: float):
        """Move the simulated clock forward; timer-driven state is recomputed lazily."""
        if seconds > 0:
            self.now += seconds
            self.dirty = True

    def settle(self):
        """Fast-forward until every timer has expired (steady state). Grading uses this."""
        for _ in range(3):
            self.advance(SETTLE)
            self.converge()

    def converge(self):
        self._old = {"stp": self.stp_track, "rp": self.stp_rp, "since": self.nbr_since, "lost": self.nbr_lost,
                     "ospf": self.ospf_nbrs, "rx": self.dv_rx}
        self.nbr_since, self.nbr_lost, self.dv_rx = {}, {}, {}
        for _ in range(30):
            self._phys()
            self._bundles()
            self._oper()
            if not self._stp():
                break
        self._l3_state()
        self._domains()
        self._l3_state()
        self._hsrp()
        self._ospf()
        self._ribs()
        self.dirty = False

    def ensure(self):
        if self.dirty:
            self.converge()

    # ---------- packets ----------
    def owner(self, dn, ip) -> Interface | None:
        for f in self.devices[dn].interfaces.values():
            if f.ip == ip and f.proto:
                return f
        for (dev, ifn, g), st in self.hsrp_state.items():
            if dev == dn and st == "Active" and self.ifc(dn, ifn).hsrp[g].vip == ip:
                return self.ifc(dn, ifn)
        return None

    def resolve(self, dn, ifn, target):
        """ARP: return (device, interface, mac) or None."""
        me = self.ifc(dn, ifn)
        peers = self.l3_peers(dn, ifn)
        for od, g in peers:
            hit, mac = g.ip == target, g.mac
            for grp, h in g.hsrp.items():
                if h.vip == target and self.hsrp_state.get((od, g.name, grp)) == "Active":
                    hit, mac = True, self.hsrp_mac(g.hsrp_version, grp)
            if hit:
                if self.devices[od].kind != "pc" and ipaddress.ip_address(me.ip) not in g.net:
                    continue  # IOS ignores ARP from a sender outside the connected subnet
                return od, g, mac
        for od, g in peers:
            d = self.devices[od]
            if d.kind != "pc" and d.ip_routing and ipaddress.ip_address(me.ip) in g.net:
                r = self.lookup(od, target)
                if r and r.hops[0][1] != g.name:
                    return od, g, g.mac
        return None

    def next_hop(self, dn, src, dst):
        """Return (out-interface, next-hop ip) or (None, reason)."""
        d = self.devices[dn]
        a = ipaddress.ip_address(dst)
        if d.kind == "pc" or not d.ip_routing:
            for f in d.sorted_ifs():
                if f.ip and f.proto and a in f.net:
                    return f.name, dst
            gw = d.default_gateway
            for f in d.sorted_ifs():
                if gw and f.ip and f.proto and ipaddress.ip_address(gw) in f.net:
                    return f.name, gw
            return None, "no-gateway"
        r = self.lookup(dn, dst)
        if not r:
            return None, "no-route"
        h = r.hops[(int(a) + int(ipaddress.ip_address(src or "0.0.0.0"))) % len(r.hops)]
        ifn, nh = h[1], h[0] or dst
        if h[0] is None and r.code not in ("C",) and not self.ifc(dn, ifn).ip:
            return None, "no-route"
        return ifn, nh

    def _learn(self, dn, ifn, od, oifn, mac_a, mac_b):
        """Populate MAC tables along the L2 path between two L3 interfaces."""
        s, t = ("l3", dn, ifn), ("l3", od, oifn)
        prev = {s: None}
        q = deque([s])
        while q:
            x = q.popleft()
            if x == t:
                break
            for y in sorted(self.adj.get(x, {}), key=str):
                if y not in prev:
                    prev[y] = x
                    q.append(y)
        if t not in prev:
            return
        path = [t]
        while prev[path[-1]]:
            path.append(prev[path[-1]])
        path.reverse()
        for i, node in enumerate(path):
            if node[0] == "sw":
                d = self.devices[node[1]]
                for j, mac in ((i - 1, mac_a), (i + 1, mac_b)):
                    port = self.adj[node][path[j]][0]
                    if port != "CPU":
                        d.mac_table[(node[2], mac)] = port

    def trace(self, dn, dst, src=None, max_hops=30):
        """One-way forwarding. Returns (ok, [device, ...], reason, [hop ip, ...])."""
        path, ips = [dn], []
        cur = dn
        for _ in range(max_hops):
            if self.owner(cur, dst):
                return True, path, "delivered", ips
            ifn, nh = self.next_hop(cur, src, dst)
            if ifn is None:
                return False, path, nh, ips
            f = self.ifc(cur, ifn)
            if not f.proto or not f.ip:
                return False, path, "interface-down", ips
            if f.type == "Serial":
                pr = self.peer(cur, ifn)
                res = (pr[0], self.ifc(*pr), "-")
            else:
                res = self.resolve(cur, ifn, nh)
            if not res:
                return False, path, "arp-failed", ips
            od, g, mac = res
            if f.type != "Serial":
                self.devices[cur].arp[nh] = (mac, ifn)
                self.devices[od].arp.setdefault(f.ip, (f.mac, g.name))
                self._learn(cur, ifn, od, g.name, f.mac, mac)
            path.append(od)
            ips.append(g.ip if not self.owner(od, dst) else dst)
            if self.owner(od, dst):
                return True, path, "delivered", ips
            if self.devices[od].kind == "pc" or not self.devices[od].ip_routing:
                return False, path, "not-a-router", ips
            cur = od
        return False, path, "ttl-exceeded", ips

    def ping(self, dn, dst, src=None):
        self.ensure()
        own = self.owner(dn, dst)
        if own:
            return True, "local"
        if src is None:
            ifn, why = self.next_hop(dn, None, dst)
            if ifn is None:
                return False, why
            src = self.ifc(dn, ifn).ip
            if src is None:
                return False, "no-source"
        ok, path, why, _ = self.trace(dn, dst, src)
        if not ok:
            return False, why
        ok, _, why, _ = self.trace(path[-1], src, dst)
        return (True, "reply") if ok else (False, "no-return:" + why)


def IF_SPEED(f: Interface) -> int:
    from .model import IF_BW
    return int(f.speed) if f.speed.isdigit() else int(IF_BW[f.type])
