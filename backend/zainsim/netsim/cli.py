"""IOS-style command parser and configuration handlers."""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Callable

from . import show
from .engine import Network
from .model import (HsrpGroup, OspfProcess, SimpleProcess, StaticRoute, Vlan, fmt_vlans, if_type,
                    mask_to_plen, parse_ifname, vlan_list)

INVALID = "% Invalid input detected at '^' marker."


class CliError(Exception):
    pass


@dataclass
class Cmd:
    modes: tuple[str, ...]
    toks: list[str]
    fn: Callable
    no: bool
    help: str


CMDS: list[Cmd] = []


def cmd(modes: str, *patterns: str, no=False):
    def deco(fn):
        for p in patterns:
            CMDS.append(Cmd(tuple(modes.split()), p.split(), fn, no, p))
        return fn
    return deco


def _valid_ip(t):
    try:
        ipaddress.IPv4Address(t)
        return True
    except ValueError:
        return False


def _valid_wild(t):
    return _valid_ip(t)


ACCEPT: dict[str, Callable[[str], bool]] = {
    "IP": _valid_ip, "MASK": lambda t: _valid_ip(t) and mask_to_plen(t) is not None, "WILD": _valid_wild,
    "INT": str.isdigit, "WORD": lambda t: True, "LINE": lambda t: True,
    "IF": lambda t: parse_ifname(t) is not None or bool(re.fullmatch(r"[A-Za-z-]+", t)),
    "VLANS": lambda t: vlan_list(t) is not None,
}


def match(mode: str, words: list[str], no: bool):
    """Return (Cmd, args). Raises CliError with an IOS-style message."""
    cands = [(c, 0, {}) for c in CMDS if mode in c.modes and (c.no or not no)]
    i = 0
    while i < len(words):
        w = words[i]
        kw, par = [], []
        for c, p, a in cands:
            if p < len(c.toks):
                (par if c.toks[p][0] == "<" else kw).append((c, p, a))
        hits = {c.toks[p] for c, p, _ in kw if c.toks[p].lower().startswith(w.lower())}
        exact = {h for h in hits if h.lower() == w.lower()}
        if exact:
            hits = exact
        if len(hits) > 1:
            raise CliError(f'% Ambiguous command:  "{" ".join(words)}"')
        if hits:
            h = hits.pop()
            cands = [(c, p + 1, a) for c, p, a in kw if c.toks[p] == h]
            i += 1
            continue
        nxt, adv = [], 1
        for c, p, a in par:
            name, typ = c.toks[p][1:-1].split(":")
            if not ACCEPT[typ](w):
                continue
            val = w
            if typ == "LINE":
                nxt.append((c, p + 1, {**a, name: " ".join(words[i:])}))
                adv = len(words) - i
                continue
            if typ == "IF":
                full = parse_ifname(w)
                if full is None:
                    full = parse_ifname(w + words[i + 1]) if i + 1 < len(words) else None
                    if full is None:
                        if i + 1 >= len(words):
                            raise CliError("% Incomplete command.")
                        continue
                    adv = 2
                val = full
            nxt.append((c, p + 1, {**a, name: val}))
        if not nxt:
            raise CliError(INVALID if par or kw else INVALID)
        cands, i = nxt, i + adv
    done = [(c, a) for c, p, a in cands if p == len(c.toks)]
    if not done:
        raise CliError("% Incomplete command.")
    return done[0]


def help_for(mode: str, text: str) -> str:
    words = text.split()
    partial = "" if text.endswith(" ") or not text else words.pop()
    no = False
    if words and words[0] == "no":
        no, words = True, words[1:]
    opts = set()
    for c in CMDS:
        if mode not in c.modes or (no and not c.no):
            continue
        p, ok = 0, True
        for w in words:
            if p >= len(c.toks) or not (c.toks[p][0] == "<" or c.toks[p].lower().startswith(w.lower())):
                ok = False
                break
            if c.toks[p] == "<x:LINE>":
                ok = False
                break
            p += 1
        if ok:
            if p == len(c.toks):
                if not partial:
                    opts.add("<cr>")
            elif c.toks[p][0] == "<":
                if not partial:
                    nm, ty = c.toks[p][1:-1].split(":")
                    opts.add({"IP": "A.B.C.D", "MASK": "A.B.C.D", "WILD": "A.B.C.D", "INT": f"<{nm}>", "IF": "INTERFACE", "VLANS": "WORD"}.get(ty, "WORD"))
            elif c.toks[p].lower().startswith(partial.lower()):
                opts.add(c.toks[p])
    if not opts:
        return "% Unrecognized command"
    return "\n".join("  " + o for o in sorted(opts))


def complete(mode: str, text: str) -> str:
    if not text or text.endswith(" "):
        return text
    h = [x.strip() for x in help_for(mode, text).splitlines() if x.strip()[:1] not in ("<", "%") and x.strip() not in ("WORD", "INTERFACE", "A.B.C.D")]
    return text[: text.rfind(" ") + 1] + h[0] + " " if len(h) == 1 else text


CFG = "config if vlan router sub line range"


class Session:
    def __init__(self, net: Network, dev: str, quiet=False):
        self.net, self.dev_name, self.quiet = net, dev, quiet
        self.mode = "pc" if net.devices[dev].kind == "pc" else "exec"
        self.ifs: list[str] = []
        self.vlan: int | None = None
        self.proc = None
        self.line = None

    @property
    def d(self):
        return self.net.devices[self.dev_name]

    def to_state(self):
        return {"mode": self.mode, "ifs": self.ifs, "vlan": self.vlan,
                "proc": ([self.proc.pid, "ospf"] if isinstance(self.proc, OspfProcess) else [self.proc.asn, self.proc.kind]) if self.proc else None, "line": self.line}

    def load_state(self, s):
        self.mode, self.ifs, self.vlan, self.line = s["mode"], s["ifs"], s["vlan"], s["line"]
        if s["proc"]:
            n, k = s["proc"]
            self.proc = self.d.ospf.get(n) if k == "ospf" else next((x for x in self.d.simple if x.kind == k and x.asn == n), None)

    @property
    def prompt(self):
        h = self.d.hostname
        sub = self.mode == "if" and self.ifs and "." in self.ifs[0]
        return h + {"exec": ">", "priv": "#", "pc": "> ", "config": "(config)#", "if": "(config-subif)#" if sub else "(config-if)#",
                    "range": "(config-if-range)#", "vlan": "(config-vlan)#", "router": "(config-router)#", "line": "(config-line)#"}[self.mode]

    # entry point
    def execute(self, raw: str) -> str:
        line = raw.strip()
        if not line or line.startswith("!"):
            return ""
        if line.endswith("?"):
            return help_for(self.mode, line[:-1] if line[:-1].endswith(" ") or " " not in line else line[:-1])
        try:
            out = self._run(line)
        except CliError as e:
            return str(e)
        return out or ""

    def _run(self, line: str) -> str:
        words = line.split()
        w0 = words[0].lower()
        if self.mode == "pc":
            c, a = match("pc", words, False)
            return c.fn(self, False, **a) or ""
        cfg = self.mode not in ("exec", "priv")
        if cfg and w0 == "do":
            words = words[1:]
            if not words:
                raise CliError("% Incomplete command.")
            c, a = match("priv", words, False)
            return c.fn(self, False, **a) or ""
        no = False
        if cfg and w0 in ("no", "default") and len(words) > 1 and not (w0 == "default" and words[1].lower().startswith("int")):
            if w0 == "no" or (w0 == "default" and not words[1].startswith("-")):
                no, words = True, words[1:]
        modes = [self.mode if self.mode != "range" else "if"]
        if cfg and self.mode != "config":
            modes.append("config")
        err = None
        for m in modes:
            try:
                c, a = match(m, words, no)
            except CliError as e:
                err = e if err is None or str(err) == INVALID else err
                continue
            if m == "config" and self.mode != "config" and "config" not in ("if",):
                self.mode, self.proc = "config", None
            out = c.fn(self, no, **a)
            if m != "priv" and cfg:
                self.net.dirty = True
            return out or ""
        raise err

    def cur_ifs(self):
        return [self.d.interfaces[n] for n in self.ifs]


# ---------------------------------------------------------------- exec / navigation
@cmd("exec priv", "enable")
def _(s, no):
    s.mode = "priv"


@cmd("exec priv", "disable")
def _(s, no):
    s.mode = "exec"


@cmd("priv", "configure terminal")
def _(s, no):
    s.mode = "config"
    return "Enter configuration commands, one per line.  End with CNTL/Z."


@cmd("exec priv", "exit", "logout")
def _(s, no):
    s.mode = "exec"


@cmd("config if vlan router line", "exit")
def _(s, no):
    s.mode = "priv" if s.mode == "config" else "config"
    s.proc = None


@cmd("config if vlan router line", "end")
def _(s, no):
    s.mode, s.proc = "priv", None


@cmd("priv", "copy running-config startup-config", "write", "write memory")
def _(s, no):
    s.d.startup = show.running_config(s.d)
    return "Building configuration...\n[OK]"


@cmd("priv", "clear mac address-table dynamic")
def _(s, no):
    s.d.mac_table.clear()


@cmd("priv", "clear mac address-table dynamic interface <i:IF>")
def _(s, no, i):
    s.d.mac_table = {k: v for k, v in s.d.mac_table.items() if v != i}


@cmd("priv", "clear arp-cache", "clear ip arp")
def _(s, no):
    s.d.arp.clear()


@cmd("priv", "clear ip ospf process")
def _(s, no):
    for p in s.d.ospf.values():
        p.active_rid = None
    s.net.dr_role = {k: v for k, v in s.net.dr_role.items() if k[0] != s.dev_name}
    # neighbours re-elect while this router is absent
    saved = {p.pid: p.shutdown for p in s.d.ospf.values()}
    for p in s.d.ospf.values():
        p.shutdown = True
    s.net.converge()
    for p in s.d.ospf.values():
        p.shutdown = saved[p.pid]
        p.active_rid = None
    s.net.converge()
    return "Reset ALL OSPF processes? [no]: yes"


def _ping(s, dst, src=None):
    if not _valid_ip(dst):
        return f"% Unrecognized host or address."
    s.net.ensure()
    if dst == "255.255.255.255":
        return "Broadcast ping is not supported by this simulator."
    ok, why = s.net.ping(s.dev_name, dst, src)
    return (f"Type escape sequence to abort.\nSending 5, 100-byte ICMP Echos to {dst}, timeout is 2 seconds:\n"
            + ("!!!!!\nSuccess rate is 100 percent (5/5), round-trip min/avg/max = 1/2/4 ms" if ok else
               ("U.U.U" if why in ("no-route-remote",) else ".....") + "\nSuccess rate is 0 percent (0/5)"))


@cmd("exec priv", "ping <ip:WORD>")
def _(s, no, ip):
    return _ping(s, ip)


@cmd("exec priv", "ping <ip:IP> source <src:WORD>")
def _(s, no, ip, src):
    s.net.ensure()
    i = parse_ifname(src)
    if i and i in s.d.interfaces:
        src = s.d.interfaces[i].ip
    if not src or not _valid_ip(src) or not s.net.owner(s.dev_name, src):
        return "% Invalid source"
    return _ping(s, ip, src)


@cmd("exec priv", "ping <ip:IP> source <a:IF>")
def _(s, no, ip, a):
    s.net.ensure()
    f = s.d.interfaces.get(a)
    return _ping(s, ip, f.ip) if f and f.ip else "% Invalid source"


def _trace(s, dst):
    s.net.ensure()
    ifn, _w = s.net.next_hop(s.dev_name, None, dst)
    src = s.net.ifc(s.dev_name, ifn).ip if ifn else None
    ok, path, why, ips = s.net.trace(s.dev_name, dst, src)
    o = [f"Tracing the route to {dst}"]
    for i, ip in enumerate(ips, 1):
        o.append(f"{i:>3} {ip} 1 msec 1 msec 2 msec")
    if not ok:
        o += [f"{len(ips) + 1:>3}  *  *  *", f"{len(ips) + 2:>3}  *  *  *  (stopped)"]
    return "\n".join(o)


@cmd("exec priv", "traceroute <ip:IP>")
def _(s, no, ip):
    return _trace(s, ip)


# ---------------------------------------------------------------- PC
@cmd("pc", "ping <ip:IP>")
def _(s, no, ip):
    s.net.ensure()
    ok, why = s.net.ping(s.dev_name, ip)
    f = next(iter(s.d.interfaces.values()))
    if ok:
        return "\n".join(f"84 bytes from {ip} icmp_seq={i} time=1.{i} ms" for i in range(1, 5))
    if why == "no-gateway":
        return "No gateway found" if not s.d.default_gateway else f"host ({s.d.default_gateway}) not reachable"
    return "\n".join(f"{ip} icmp_seq={i} timeout" for i in range(1, 5))


@cmd("pc", "tracert <ip:IP>", "traceroute <ip:IP>", "trace <ip:IP>")
def _(s, no, ip):
    return _trace(s, ip)


@cmd("pc", "ipconfig", "show ip", "ipconfig /all")
def _(s, no):
    f = next(iter(s.d.interfaces.values()))
    return (f"NAME        : {s.d.name}\nIP/MASK     : {f.ip or '0.0.0.0'}/{f.plen}\nGATEWAY     : {s.d.default_gateway or '0.0.0.0'}\n"
            f"MAC         : {f.mac}\nLINK        : {'up' if f.link else 'down'}")


@cmd("pc", "arp -a", "arp", "show arp")
def _(s, no):
    return "\n".join(f"{ip:<16} {m}" for ip, (m, _i) in s.d.arp.items()) or "arp table is empty"


@cmd("pc", "ip <ip:IP> <m:MASK> <gw:IP>")
def _(s, no, ip, m, gw):
    f = next(iter(s.d.interfaces.values()))
    f.ip, f.plen, s.d.default_gateway = ip, mask_to_plen(m), gw
    s.net.dirty = True
    return f"{s.d.name} : {ip} {m} gateway {gw}"


@cmd("pc", "ip <cidr:WORD> <gw:IP>")
def _(s, no, cidr, gw):
    try:
        i = ipaddress.ip_interface(cidr)
    except ValueError:
        raise CliError("Invalid address")
    f = next(iter(s.d.interfaces.values()))
    f.ip, f.plen, s.d.default_gateway = str(i.ip), i.network.prefixlen, gw
    s.net.dirty = True
    return f"{s.d.name} : {i} gateway {gw}"


# ---------------------------------------------------------------- show
def shw(modes, *patterns):
    def deco(fn):
        def wrap(s, no, **a):
            s.net.ensure()
            return fn(s, **a)
        for p in patterns:
            CMDS.append(Cmd(tuple(modes.split()), p.split(), wrap, False, p))
        return fn
    return deco


EP = "exec priv"


def need_if(s, i):
    if i not in s.d.interfaces:
        raise CliError(INVALID)
    return s.d.interfaces[i]


def sw_only(s):
    if not s.d.is_switch:
        raise CliError(INVALID)


shw("priv", "show running-config")(lambda s: "Building configuration...\n\nCurrent configuration:\n!\n" + show.running_config(s.d))
shw("priv", "show startup-config")(lambda s: s.d.startup or "startup-config is not present")
shw("priv", "show running-config interface <i:IF>")(lambda s, i: "Building configuration...\n\n" + "\n".join(show.if_config(s.d, need_if(s, i))) + "\nend")


@shw("priv", "show running-config | section <x:LINE>", "show running-config | include <x:LINE>", "show running-config | begin <x:LINE>")
def _(s, x):
    cfg = show.running_config(s.d).splitlines()
    out, on = [], False
    for ln in cfg:
        if not ln.startswith(" "):
            on = x.lower() in ln.lower()
        if on or x.lower() in ln.lower():
            out.append(ln)
    return "\n".join(out)


shw(EP, "show ip interface brief")(lambda s: show.ip_int_brief(s.d))
shw(EP, "show interfaces")(lambda s: "\n".join(show.interfaces(s.d, f) for f in s.d.sorted_ifs()))
shw(EP, "show interfaces <i:IF>")(lambda s, i: show.interfaces(s.d, need_if(s, i)))


@shw(EP, "show ip interface <i:IF>")
def _(s, i):
    f = need_if(s, i)
    return f"{f.name} is {f.status}, line protocol is {'up' if f.proto else 'down'}\n  Internet address is {f.ip + '/' + str(f.plen) if f.ip else 'not set'}\n  MTU is {f.mtu} bytes"


@shw(EP, "show interfaces description")
def _(s):
    return f"{'Interface':<31}{'Status':<15}{'Protocol':<9}Description\n" + "\n".join(
        f"{show.short(f.name):<31}{'admin down' if f.shutdown else f.status:<15}{'up' if f.proto else 'down':<9}{f.description}" for f in s.d.sorted_ifs())


@shw(EP, "show interfaces status")
def _(s):
    sw_only(s)
    return show.int_status(s.net, s.d)


@shw(EP, "show interfaces trunk")
def _(s):
    sw_only(s)
    return show.int_trunk(s.net, s.d)


@shw(EP, "show interfaces switchport")
def _(s):
    sw_only(s)
    return "\n\n".join(show.int_switchport(s.d, f) for f in s.d.sorted_ifs() if f.is_phys or f.type == "Port-channel")


@shw(EP, "show interfaces <i:IF> switchport")
def _(s, i):
    sw_only(s)
    return show.int_switchport(s.d, need_if(s, i))


@shw(EP, "show vlan brief", "show vlan")
def _(s):
    sw_only(s)
    return show.vlan_brief(s.d)


@shw(EP, "show mac address-table", "show mac address-table dynamic")
def _(s):
    sw_only(s)
    return show.mac_table(s.d)


shw(EP, "show arp", "show ip arp")(lambda s: show.arp(s.net, s.d))
shw(EP, "show ip route")(lambda s: show.ip_route(s.net, s.d))
shw(EP, "show ip route static")(lambda s: show.ip_route(s.net, s.d, "S"))
shw(EP, "show ip route ospf")(lambda s: show.ip_route(s.net, s.d, "O"))
shw(EP, "show ip route connected")(lambda s: show.ip_route(s.net, s.d, "C"))
shw(EP, "show ip route rip")(lambda s: show.ip_route(s.net, s.d, "R"))
shw(EP, "show ip route eigrp")(lambda s: show.ip_route(s.net, s.d, "D"))
shw(EP, "show ip eigrp neighbors")(lambda s: show.eigrp_neighbors(s.net, s.d))
shw(EP, "show ip eigrp topology")(lambda s: show.eigrp_topology(s.net, s.d))
shw(EP, "show ip eigrp interfaces")(lambda s: show.eigrp_interfaces(s.net, s.d))
shw(EP, "show ip rip database")(lambda s: show.rip_database(s.net, s.d))
shw(EP, "show ip route <ip:IP>")(lambda s, ip: show.ip_route_lookup(s.net, s.d, ip))
shw(EP, "show ip protocols")(lambda s: show.ip_protocols(s.net, s.d))
shw(EP, "show ip ospf neighbor")(lambda s: show.ospf_neighbor(s.net, s.d))
shw(EP, "show ip ospf interface")(lambda s: show.ospf_interface(s.net, s.d, False))
shw(EP, "show ip ospf interface brief")(lambda s: show.ospf_interface(s.net, s.d, True))
shw(EP, "show ip ospf interface <i:IF>")(lambda s, i: show.ospf_interface(s.net, s.d, False, i))
shw(EP, "show ip ospf database")(lambda s: show.ospf_database(s.net, s.d))
shw(EP, "show ip ospf")(lambda s: "\n".join(f' Routing Process "ospf {p.pid}" with ID {p.active_rid}\n Reference bandwidth unit is {p.ref_bw} mbps' for p in s.d.ospf.values()))


@shw(EP, "show spanning-tree")
def _(s):
    sw_only(s)
    return show.spanning_tree(s.net, s.d)


@shw(EP, "show spanning-tree vlan <v:INT>")
def _(s, v):
    sw_only(s)
    return show.spanning_tree(s.net, s.d, int(v))


@shw(EP, "show etherchannel summary")
def _(s):
    sw_only(s)
    return show.etherchannel_summary(s.net, s.d)


@shw(EP, "show etherchannel load-balance")
def _(s):
    sw_only(s)
    return f"EtherChannel Load-Balancing Configuration:\n        {s.d.ec_lb}"


shw(EP, "show standby")(lambda s: show.standby(s.net, s.d, False))
shw(EP, "show standby brief")(lambda s: show.standby(s.net, s.d, True))
shw(EP, "show version")(lambda s: show.BANNER + f"\nModel: {s.d.kind}")


@shw(EP, "show controllers <i:IF>")
def _(s, i):
    f = need_if(s, i)
    if f.type != "Serial":
        return f"Interface {i}: Ethernet"
    return f"Interface {i}\n{'DCE V.35, clock rate ' + str(f.clock_rate or 'not set') if (s.dev_name, i) in s.net.dce else 'DTE V.35 TX and RX clocks detected'}"


# ---------------------------------------------------------------- global config
@cmd("config", "hostname <n:WORD>", no=True)
def _(s, no, n):
    s.d.hostname = s.d.name if no else n


@cmd("config", "enable secret <p:WORD>", no=True)
def _(s, no, p):
    s.d.enable_secret = None if no else p


@cmd("config", "enable secret", "enable password", no=True)
def _(s, no):
    if not no:
        raise CliError("% Incomplete command.")
    s.d.enable_secret = None


@cmd("config", "enable password <p:WORD>", no=True)
def _(s, no, p):
    s.d.enable_password = None if no else p


@cmd("config", "service password-encryption", no=True)
def _(s, no):
    s.d.pw_encrypt = not no


@cmd("config", "banner motd <x:LINE>", no=True)
def _(s, no, x):
    s.d.banner = None if no else x.strip("#^$")


@cmd("config", "ip routing", no=True)
def _(s, no):
    if s.d.kind == "switch":
        raise CliError(INVALID)
    s.d.ip_routing = not no


@cmd("config", "ip default-gateway <g:IP>", no=True)
def _(s, no, g):
    s.d.default_gateway = None if no else g


for _c in ("ip domain-lookup", "ip cef", "ip classless", "cdp run"):
    @cmd("config", _c, no=True)
    def _(s, no):
        return None


def _static(s, no, n, m, nh=None, i=None, ad="1"):
    if s.d.kind == "switch":
        raise CliError(INVALID)
    try:
        net = ipaddress.ip_network(f"{n}/{mask_to_plen(m)}")
    except ValueError:
        raise CliError("%Inconsistent address and mask")
    if i and i not in s.d.interfaces:
        raise CliError(INVALID)
    if no:
        before = len(s.d.static)
        s.d.static = [r for r in s.d.static if not (r.net == net and (nh is None and i is None or r.next_hop == nh and r.exit_if == i))]
        return None if len(s.d.static) < before else "%No matching route to delete"
    if not 1 <= int(ad) <= 255:
        raise CliError(INVALID)
    if nh and any(f.ip == nh for f in s.d.interfaces.values()):
        raise CliError("%Invalid next hop address (it's this router)")
    s.d.static = [r for r in s.d.static if not (r.net == net and r.next_hop == nh and r.exit_if == i)]
    s.d.static.append(StaticRoute(net, nh, i, int(ad)))


@cmd("config", "ip route <n:IP> <m:MASK>", no=True)
def _(s, no, n, m):
    if not no:
        raise CliError("% Incomplete command.")
    return _static(s, no, n, m)


@cmd("config", "ip route <n:IP> <m:MASK> <nh:IP>", "ip route <n:IP> <m:MASK> <nh:IP> <ad:INT>", no=True)
def _(s, no, n, m, nh, ad="1"):
    return _static(s, no, n, m, nh=nh, ad=ad)


@cmd("config", "ip route <n:IP> <m:MASK> <i:IF>", "ip route <n:IP> <m:MASK> <i:IF> <ad:INT>", no=True)
def _(s, no, n, m, i, ad="1"):
    return _static(s, no, n, m, i=i, ad=ad)


@cmd("config", "ip route <n:IP> <m:MASK> <i:IF> <nh:IP>", "ip route <n:IP> <m:MASK> <i:IF> <nh:IP> <ad:INT>", no=True)
def _(s, no, n, m, i, nh, ad="1"):
    return _static(s, no, n, m, nh=nh, i=i, ad=ad)


def _get_if(s, name, create=True):
    d, t = s.d, if_type(name)
    if name in d.interfaces:
        return d.interfaces[name]
    base = name.split(".")[0]
    ok = t == "Loopback" or (t == "Vlan" and d.is_switch and 1 <= int(name[4:]) <= 4094) or (t == "Port-channel" and d.is_switch) \
        or ("." in name and d.kind == "router" and base in d.interfaces and d.interfaces[base].is_phys)
    if not ok or not create:
        raise CliError(INVALID)
    return d.add_if(name)


@cmd("config", "interface <i:IF>", no=True)
def _(s, no, i):
    if no:
        f = s.d.interfaces.get(i)
        if f and (not f.is_phys):
            del s.d.interfaces[i]
            if f.type == "Port-channel":
                for m in s.d.interfaces.values():
                    if m.channel and m.channel[0] == int(i[12:]):
                        m.channel, m.shutdown = None, True
            return None
        raise CliError("% Cannot remove physical interface")
    _get_if(s, i)
    s.mode, s.ifs = "if", [i]


@cmd("config", "interface range <x:LINE>")
def _(s, no, x):
    out = []
    for part in x.split(","):
        m = re.fullmatch(r"\s*([A-Za-z-]+)\s*((?:\d+/)*)(\d+)\s*(?:-\s*([A-Za-z-]*)\s*(?:(?:\d+/)*)(\d+))?\s*", part)
        if not m:
            raise CliError(INVALID)
        for k in range(int(m[3]), int(m[5] or m[3]) + 1):
            n = parse_ifname(f"{m[1]}{m[2]}{k}")
            if n is None:
                raise CliError(INVALID)
            _get_if(s, n, create=if_type(n) in ("Vlan",))
            out.append(n)
    s.mode, s.ifs = "range", out


@cmd("config", "default interface <i:IF>")
def _(s, no, i):
    f = need_if(s, i)
    new = type(f)(f.name, f.mac)
    if s.d.is_switch and f.is_phys:
        new.switchport = True
    elif s.d.kind == "router":
        new.shutdown = f.shutdown
    s.d.interfaces[i] = new
    return f"Interface {i} set to default configuration"


@cmd("config vlan", "vlan <v:VLANS>", no=True)
def _(s, no, v):
    sw_only(s)
    ids = vlan_list(v)
    if any(1002 <= i <= 1005 for i in ids) or (no and 1 in ids):
        raise CliError("%Default VLAN %s may not be %s." % (v, "deleted" if no else "created"))
    for i in ids:
        if no:
            s.d.vlans.pop(i, None)
        else:
            s.d.vlans.setdefault(i, Vlan(i, f"VLAN{i:04d}"))
    if not no:
        s.mode, s.vlan = "vlan", min(ids)


@cmd("vlan", "name <n:WORD>", no=True)
def _(s, no, n):
    s.d.vlans[s.vlan].name = f"VLAN{s.vlan:04d}" if no else n


@cmd("vlan", "shutdown", no=True)
def _(s, no):
    s.d.vlans[s.vlan].shutdown = not no


@cmd("config", "spanning-tree mode <m:WORD>")
def _(s, no, m):
    sw_only(s)
    hit = [x for x in ("pvst", "rapid-pvst") if x.startswith(m)]
    if len(hit) != 1:
        raise CliError(INVALID)
    s.d.stp_mode = hit[0]


@cmd("config", "spanning-tree vlan <v:VLANS>", no=True)
def _(s, no, v):
    sw_only(s)
    for i in vlan_list(v):
        (s.d.stp_disabled.add if no else s.d.stp_disabled.discard)(i)


@cmd("config", "spanning-tree vlan <v:VLANS> priority <p:INT>", no=True)
def _(s, no, v, p):
    sw_only(s)
    if int(p) % 4096 or int(p) > 61440:
        raise CliError("% Bridge Priority must be in increments of 4096.\n% Allowed values are:\n  0     4096  8192  12288 16384 20480 24576 28672\n  32768 36864 40960 45056 49152 53248 57344 61440")
    for i in vlan_list(v):
        s.d.stp_prio.pop(i, None) if no else s.d.stp_prio.__setitem__(i, int(p))


def _stp_time(s, no, v, t, table, lo, hi, label):
    sw_only(s)
    if not no and not lo <= int(t) <= hi:
        raise CliError(f"% Invalid {label}. Valid range is {lo}-{hi} seconds.")
    for i in vlan_list(v):
        table(s.d).pop(i, None) if no else table(s.d).__setitem__(i, int(t))


@cmd("config", "spanning-tree vlan <v:VLANS> forward-time <t:INT>", no=True)
def _(s, no, v, t):
    _stp_time(s, no, v, t, lambda d: d.stp_fwd, 4, 30, "forward delay")


@cmd("config", "spanning-tree vlan <v:VLANS> max-age <t:INT>", no=True)
def _(s, no, v, t):
    _stp_time(s, no, v, t, lambda d: d.stp_maxage, 6, 40, "max age")


@cmd("config", "spanning-tree vlan <v:VLANS> hello-time <t:INT>", no=True)
def _(s, no, v, t):
    _stp_time(s, no, v, t, lambda d: d.stp_hello, 1, 10, "hello time")


@cmd("config", "spanning-tree vlan <v:VLANS> root primary")
def _(s, no, v):
    sw_only(s)
    s.net.converge()
    for i in vlan_list(v):
        sv = s.net.stp.get(s.dev_name, {}).get(i)
        cur = sv.root_prio - i if sv and sv.root_dev != s.dev_name else 32768
        s.d.stp_prio[i] = 24576 if cur > 24576 else max(0, cur - 4096)


@cmd("config", "spanning-tree vlan <v:VLANS> root secondary")
def _(s, no, v):
    sw_only(s)
    for i in vlan_list(v):
        s.d.stp_prio[i] = 28672


@cmd("config", "spanning-tree portfast default", no=True)
def _(s, no):
    sw_only(s)
    s.d.portfast_default = not no


@cmd("config", "spanning-tree portfast bpduguard default", no=True)
def _(s, no):
    sw_only(s)
    s.d.bpduguard_default = not no


@cmd("config", "port-channel load-balance <m:WORD>", no=True)
def _(s, no, m):
    sw_only(s)
    opts = ("src-mac", "dst-mac", "src-dst-mac", "src-ip", "dst-ip", "src-dst-ip")
    if not no and m not in opts:
        raise CliError(INVALID)
    s.d.ec_lb = "src-mac" if no else m


@cmd("config", "line console <n:INT>")
def _(s, no, n):
    s.mode, s.line = "line", "console"


@cmd("config", "line vty <a:INT> <b:INT>")
def _(s, no, a, b):
    s.mode, s.line = "line", "vty"


@cmd("line", "password <x:LINE>", "login", "login <x:WORD>", "exec-timeout <x:LINE>", "logging synchronous", "transport input <x:WORD>", no=True)
def _(s, no, x=""):
    return None


def _line_wrap():
    for c in CMDS:
        if c.modes == ("line",) and c.toks[0] not in ("exit", "end"):
            base = " ".join(t for t in c.toks if t[0] != "<")

            def fn(s, neg, base=base, x=""):
                lines = s.d.console if s.line == "console" else s.d.vty
                lines[:] = [y for y in lines if not y.startswith(base.split()[0])]
                if not neg:
                    lines.append(f"{base} {x}".strip())
            c.fn = fn


_line_wrap()


# ---------------------------------------------------------------- interface
def ifcmd(*patterns, no=True, pred=None):
    def deco(fn):
        def wrap(s, neg, **a):
            for f in s.cur_ifs():
                if pred and not pred(s.d, f):
                    raise CliError(INVALID)
            outs = []
            for f in list(s.cur_ifs()):
                r = fn(s, neg, f, **a)
                if r and r not in outs:
                    outs.append(r)
            return "\n".join(outs)
        for p in patterns:
            CMDS.append(Cmd(("if",), p.split(), wrap, no, p))
        return fn
    return deco


is_sw = lambda d, f: d.is_switch and (f.is_phys or f.type == "Port-channel")
is_l3 = lambda d, f: not f.switchport


def _prop(s, f, attrs):
    """Port-channel switchport settings propagate to member ports."""
    if f.type == "Port-channel":
        for m in s.net.members(s.d, f):
            for a in attrs:
                setattr(m, a, getattr(f, a))


@ifcmd("description <x:LINE>")
def _(s, no, f, x):
    f.description = "" if no else x


@ifcmd("description")
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")
    f.description = ""


@ifcmd("shutdown")
def _(s, no, f):
    f.shutdown = not no
    if not no:
        f.err_disabled = None
    if f.type == "Port-channel":
        for m in s.net.members(s.d, f):
            m.shutdown = not no
    if s.quiet:
        return None
    if no:
        return f"%LINK-3-UPDOWN: Interface {f.name}, changed state to up"
    return f"%LINK-5-CHANGED: Interface {f.name}, changed state to administratively down"


@ifcmd("ip address <a:IP> <m:MASK>", pred=is_l3)
def _(s, no, f, a, m):
    if no:
        f.ip, f.plen = None, 0
        return
    p = mask_to_plen(m)
    i = ipaddress.ip_interface(f"{a}/{p}")
    if p < 31 and i.ip in (i.network.network_address, i.network.broadcast_address):
        raise CliError(f"Bad mask /{p} for address {a}")
    if int(i.ip) >> 24 in range(224, 256) or int(i.ip) >> 24 in (0, 127):
        raise CliError(f"Not a valid host address - {a}")
    for o in s.d.interfaces.values():
        if o is not f and o.ip and o.net.overlaps(i.network) and f.type != "Vlan1":
            raise CliError(f"% {i.network.network_address} overlaps with {o.name}")
    f.ip, f.plen = a, p


@ifcmd("ip address", pred=is_l3)
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")
    f.ip, f.plen = None, 0


@ifcmd("encapsulation dot1q <v:INT>", "encapsulation dot1q <v:INT> native", pred=lambda d, f: "." in f.name)
def _(s, no, f, v):
    if not 1 <= int(v) <= 4094:
        raise CliError(INVALID)
    base = f.name.split(".")[0]
    for o in s.d.interfaces.values():
        if o is not f and o.name.startswith(base + ".") and o.dot1q == int(v) and not no:
            raise CliError("%Configuration of multiple subinterfaces of the same main interface with the same VID is not permitted.")
    f.dot1q = None if no else int(v)
    f.dot1q_native = False


def _native_wrap():
    for c in CMDS:
        if c.toks[:2] == ["encapsulation", "dot1q"] and c.toks[-1] == "native":
            inner = c.fn

            def fn(s, neg, **a):
                r = inner(s, neg, **a)
                for f in s.cur_ifs():
                    f.dot1q_native = not neg
                return r
            c.fn = fn


_native_wrap()


@ifcmd("encapsulation ppp", "encapsulation hdlc", pred=lambda d, f: f.type == "Serial")
def _(s, no, f):
    return None


def _wan_wrap():
    for c in CMDS:
        if c.toks in (["encapsulation", "ppp"], ["encapsulation", "hdlc"]):
            kind = c.toks[1]

            def fn(s, neg, kind=kind):
                for f in s.cur_ifs():
                    if f.type != "Serial":
                        raise CliError(INVALID)
                    f.wan_encap = "hdlc" if neg else kind
            c.fn = fn


_wan_wrap()


@ifcmd("clock rate <n:INT>", pred=lambda d, f: f.type == "Serial")
def _(s, no, f, n):
    if (s.dev_name, f.name) not in s.net.dce:
        raise CliError("%Error: This command applies only to DCE interfaces")
    f.clock_rate = None if no else int(n)


@ifcmd("speed <v:WORD>", pred=lambda d, f: f.is_phys)
def _(s, no, f, v):
    if not no and v not in ("10", "100", "1000", "auto"):
        raise CliError(INVALID)
    f.speed = "auto" if no else v


@ifcmd("duplex <v:WORD>", pred=lambda d, f: f.is_phys)
def _(s, no, f, v):
    if not no and v not in ("full", "half", "auto"):
        raise CliError(INVALID)
    f.duplex = "auto" if no else v


@ifcmd("bandwidth <n:INT>")
def _(s, no, f, n):
    f.bandwidth = None if no else int(n)


@ifcmd("ip mtu <n:INT>")
def _(s, no, f, n):
    f.mtu = 1500 if no else int(n)


@ifcmd("ip mtu")
def _(s, no, f):
    f.mtu = 1500


# switching
@ifcmd("switchport", pred=is_sw)
def _(s, no, f):
    f.switchport = not no
    if no:
        f.mode, f.access_vlan = "dynamic auto", 1
    else:
        f.ip, f.plen = None, 0


@ifcmd("switchport mode access", "switchport mode trunk", "switchport mode dynamic auto", "switchport mode dynamic desirable", pred=is_sw)
def _(s, no, f):
    return None


def _mode_wrap():
    for c in CMDS:
        if c.toks[:2] == ["switchport", "mode"]:
            m = " ".join(c.toks[2:])

            def fn(s, neg, m=m):
                for f in s.cur_ifs():
                    if not is_sw(s.d, f):
                        raise CliError(INVALID)
                    if not f.switchport:
                        raise CliError("% Command rejected: not a switching port")
                    if not neg and m == "trunk" and s.d.needs_encap and f.encap == "negotiate":
                        raise CliError("Command rejected: An interface whose trunk encapsulation is \"Auto\" can not be configured to \"trunk\" mode.")
                    f.mode = "dynamic auto" if neg else m
                    _prop(s, f, ["mode"])
            c.fn = fn


_mode_wrap()


@ifcmd("switchport mode", pred=is_sw)
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")
    f.mode = "dynamic auto"
    _prop(s, f, ["mode"])


@ifcmd("switchport access vlan <v:INT>", pred=is_sw)
def _(s, no, f, v):
    v = int(v)
    if not 1 <= v <= 4094:
        raise CliError(INVALID)
    f.access_vlan = 1 if no else v
    _prop(s, f, ["access_vlan"])
    if not no and v not in s.d.vlans:
        s.d.vlans[v] = Vlan(v, f"VLAN{v:04d}")
        return f"% Access VLAN does not exist. Creating vlan {v}"


@ifcmd("switchport access vlan", pred=is_sw)
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")
    f.access_vlan = 1
    _prop(s, f, ["access_vlan"])


@ifcmd("switchport trunk encapsulation dot1q", "switchport trunk encapsulation negotiate", pred=is_sw)
def _(s, no, f):
    f.encap = "negotiate" if no else "dot1q"
    _prop(s, f, ["encap"])


@ifcmd("switchport trunk native vlan <v:INT>", pred=is_sw)
def _(s, no, f, v):
    if not 1 <= int(v) <= 4094:
        raise CliError(INVALID)
    f.native = 1 if no else int(v)
    _prop(s, f, ["native"])


@ifcmd("switchport trunk native vlan", pred=is_sw)
def _(s, no, f):
    f.native = 1
    _prop(s, f, ["native"])


@ifcmd("switchport trunk allowed vlan <v:VLANS>", "switchport trunk allowed vlan", pred=is_sw)
def _(s, no, f, v=None):
    if v is None and not no:
        raise CliError("% Incomplete command.")
    f.allowed = None if no else vlan_list(v)
    _prop(s, f, ["allowed"])


def _allowed(kind):
    def fn(s, no, f, v=None):
        al = set(range(1, 4095))
        cur = al if f.allowed is None else set(f.allowed)
        if kind == "all":
            f.allowed = None
        elif kind == "none":
            f.allowed = set()
        else:
            vs = vlan_list(v)
            new = cur | vs if kind == "add" else cur - vs if kind == "remove" else al - vs
            f.allowed = None if new == al else new
        _prop(s, f, ["allowed"])
    return fn


for _k in ("add", "remove", "except"):
    ifcmd(f"switchport trunk allowed vlan {_k} <v:VLANS>", no=False, pred=is_sw)(_allowed(_k))
for _k in ("all", "none"):
    ifcmd(f"switchport trunk allowed vlan {_k}", no=False, pred=is_sw)(_allowed(_k))


@ifcmd("switchport nonegotiate", pred=is_sw)
def _(s, no, f):
    if not no and f.mode.startswith("dynamic"):
        raise CliError("Command rejected: Conflict between 'nonegotiate' and 'dynamic' status.")
    f.nonegotiate = not no
    _prop(s, f, ["nonegotiate"])


@ifcmd("channel-protocol <p:WORD>", pred=is_sw)
def _(s, no, f, p):
    if p not in ("lacp", "pagp"):
        raise CliError(INVALID)
    f.channel_protocol = None if no else p


@ifcmd("channel-group <g:INT> mode <m:WORD>", pred=is_sw)
def _(s, no, f, g, m):
    if no:
        f.channel = None
        return
    hit = [x for x in ("active", "passive", "desirable", "auto", "on") if x.startswith(m)]
    if m == "on":
        hit = ["on"]
    if len(hit) != 1:
        raise CliError(INVALID)
    proto = {"active": "lacp", "passive": "lacp", "desirable": "pagp", "auto": "pagp"}.get(hit[0])
    if f.channel_protocol and proto != f.channel_protocol:
        raise CliError("Command rejected (Channel protocol mismatch for interface): the interface can not be added to the channel group")
    for o in s.net.devices[s.dev_name].interfaces.values():
        if o is not f and o.channel and o.channel[0] == int(g):
            op = {"active": "lacp", "passive": "lacp", "desirable": "pagp", "auto": "pagp"}.get(o.channel[1])
            if op != proto:
                if o.name in s.ifs:
                    continue
                raise CliError(f"Command rejected (Channel protocol mismatch for interface {show.short(f.name)} in group {g})")
    name = f"Port-channel{int(g)}"
    msg = None
    if name not in s.d.interfaces:
        po = s.d.add_if(name)
        for a in ("switchport", "mode", "access_vlan", "allowed", "native", "encap", "nonegotiate"):
            setattr(po, a, getattr(f, a))
        msg = f"Creating a port-channel interface Port-channel {int(g)}"
    f.channel = (int(g), hit[0])
    return msg


@ifcmd("channel-group", pred=is_sw)
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")
    f.channel = None


@ifcmd("spanning-tree portfast", "spanning-tree portfast edge", pred=is_sw)
def _(s, no, f):
    f.portfast = not no
    if not no and not s.quiet:
        return "%Warning: portfast should only be enabled on ports connected to a single host."


@ifcmd("spanning-tree bpduguard enable", pred=is_sw)
def _(s, no, f):
    f.bpduguard = not no


@ifcmd("spanning-tree bpduguard disable", "spanning-tree bpduguard", pred=is_sw)
def _(s, no, f):
    f.bpduguard = False


@ifcmd("spanning-tree cost <c:INT>", "spanning-tree vlan <v:VLANS> cost <c:INT>", pred=is_sw)
def _(s, no, f, c, v=None):
    for i in (vlan_list(v) if v else [0]):
        f.stp_cost.pop(i, None) if no else f.stp_cost.__setitem__(i, int(c))


@ifcmd("spanning-tree cost", "spanning-tree vlan <v:VLANS> cost", pred=is_sw)
def _(s, no, f, v=None):
    for i in (vlan_list(v) if v else [0]):
        f.stp_cost.pop(i, None)


@ifcmd("spanning-tree port-priority <c:INT>", "spanning-tree vlan <v:VLANS> port-priority <c:INT>", pred=is_sw)
def _(s, no, f, c, v=None):
    if int(c) % 32 and int(c) % 16:
        raise CliError("% Port Priority must be in increments of 32")
    for i in (vlan_list(v) if v else [0]):
        f.stp_prio.pop(i, None) if no else f.stp_prio.__setitem__(i, int(c))


# OSPF interface
@ifcmd("ip ospf <p:INT> area <a:INT>", pred=is_l3)
def _(s, no, f, p, a):
    f.ospf_area = None if no else (int(p), int(a))
    if not no:
        s.d.ospf.setdefault(int(p), OspfProcess(int(p)))


@ifcmd("ip ospf cost <n:INT>", pred=is_l3)
def _(s, no, f, n):
    f.ospf_cost = None if no else int(n)


@ifcmd("ip ospf priority <n:INT>", pred=is_l3)
def _(s, no, f, n):
    if int(n) > 255:
        raise CliError(INVALID)
    f.ospf_priority = 1 if no else int(n)


@ifcmd("ip ospf hello-interval <n:INT>", pred=is_l3)
def _(s, no, f, n):
    f.ospf_hello = None if no or int(n) == 10 else int(n)


@ifcmd("ip ospf dead-interval <n:INT>", pred=is_l3)
def _(s, no, f, n):
    f.ospf_dead = None if no else int(n)


@ifcmd("ip ospf cost", "ip ospf priority", "ip ospf hello-interval", "ip ospf dead-interval", "ip ospf network", pred=is_l3)
def _(s, no, f):
    if not no:
        raise CliError("% Incomplete command.")


def _ospf_no():
    attr = {"cost": ("ospf_cost", None), "priority": ("ospf_priority", 1), "hello-interval": ("ospf_hello", None),
            "dead-interval": ("ospf_dead", None), "network": ("ospf_net", None)}
    for c in CMDS:
        if len(c.toks) == 3 and c.toks[:2] == ["ip", "ospf"] and c.toks[2] in attr:
            at, dv = attr[c.toks[2]]

            def fn(s, neg, at=at, dv=dv):
                if not neg:
                    raise CliError("% Incomplete command.")
                for f in s.cur_ifs():
                    setattr(f, at, dv)
            c.fn = fn


_ospf_no()


@ifcmd("ip ospf network <t:WORD>", pred=is_l3)
def _(s, no, f, t):
    hit = [x for x in ("broadcast", "point-to-point") if x.startswith(t)]
    if not hit:
        raise CliError(INVALID)
    f.ospf_net = None if no else hit[0].upper().replace("-", "_")


# HSRP
def _grp(f, g):
    return f.hsrp.setdefault(int(g), HsrpGroup())


def _hs_ok(f, g):
    if int(g) > (4095 if f.hsrp_version == 2 else 255):
        raise CliError(INVALID)


@ifcmd("standby version <v:INT>", pred=is_l3)
def _(s, no, f, v):
    if v not in ("1", "2"):
        raise CliError(INVALID)
    f.hsrp_version = 1 if no else int(v)


@ifcmd("standby <g:INT> ip <a:IP>", pred=is_l3)
def _(s, no, f, g, a):
    _hs_ok(f, g)
    if no:
        f.hsrp.pop(int(g), None)
        return
    if f.ip and ipaddress.ip_address(a) not in f.net:
        raise CliError("% Warning: address is not within a subnet on this interface")
    if f.ip == a:
        raise CliError("% Address cannot be the interface IP address")
    _grp(f, g).vip = a


@ifcmd("standby <g:INT> ip", "standby <g:INT>", pred=is_l3)
def _(s, no, f, g):
    if not no:
        raise CliError("% Incomplete command.")
    f.hsrp.pop(int(g), None)


@ifcmd("standby <g:INT> priority <p:INT>", pred=is_l3)
def _(s, no, f, g, p):
    _hs_ok(f, g)
    if int(p) > 255:
        raise CliError(INVALID)
    _grp(f, g).priority = 100 if no else int(p)


@ifcmd("standby <g:INT> priority", pred=is_l3)
def _(s, no, f, g):
    _grp(f, g).priority = 100


@ifcmd("standby <g:INT> preempt", pred=is_l3)
def _(s, no, f, g):
    _hs_ok(f, g)
    _grp(f, g).preempt = not no


# ---------------------------------------------------------------- routing processes
@cmd("config", "router ospf <p:INT>", no=True)
def _(s, no, p):
    if s.d.kind == "switch":
        raise CliError(INVALID)
    if no:
        s.d.ospf.pop(int(p), None)
        return
    s.proc = s.d.ospf.setdefault(int(p), OspfProcess(int(p)))
    s.mode = "router"


def _simple(s, no, kind, asn):
    if s.d.kind == "switch":
        raise CliError(INVALID)
    cur = next((x for x in s.d.simple if x.kind == kind and x.asn == asn), None)
    if no:
        if cur:
            s.d.simple.remove(cur)
        return
    if cur is None:
        cur = SimpleProcess(kind, asn)
        s.d.simple.append(cur)
    s.mode, s.proc = "router", cur


@cmd("config", "router rip", no=True)
def _(s, no):
    return _simple(s, no, "rip", 0)


@cmd("config", "router eigrp <a:INT>", no=True)
def _(s, no, a):
    return _simple(s, no, "eigrp", int(a))


def osp(s):
    if not isinstance(s.proc, OspfProcess):
        raise CliError(INVALID)
    return s.proc


def _store(s, no, text):
    lines = s.proc.lines
    if no:
        if text in lines:
            lines.remove(text)
    elif text not in lines:
        lines.append(text)


@cmd("router", "network <a:IP> <w:WILD> area <ar:INT>", no=True)
def _(s, no, a, w, ar):
    p = osp(s)
    wi = int(ipaddress.IPv4Address(w))
    if bin(wi).count("1") and "10" in f"{wi:032b}".lstrip("0") and mask_to_plen(w) is not None and wi >> 31:
        wi ^= 0xFFFFFFFF  # IOS converts a subnet mask to a wildcard
    w = str(ipaddress.IPv4Address(wi))
    a = str(ipaddress.IPv4Address(int(ipaddress.IPv4Address(a)) & ~wi & 0xFFFFFFFF))
    p.networks = [n for n in p.networks if n[:2] != (a, w)]
    if not no:
        p.networks.append((a, w, int(ar)))


@cmd("router", "network <a:IP>", "network <a:IP> <w:WILD>", no=True)
def _(s, no, a, w=""):
    if isinstance(s.proc, OspfProcess):
        raise CliError("% Incomplete command.")
    if s.proc.kind == "rip":
        if w:
            raise CliError(INVALID)
        from .dv import classful
        a = str(classful(ipaddress.ip_network(f"{a}/32")).network_address)  # IOS stores the classful network
    _store(s, no, f"network {a} {w}".strip())


@cmd("router", "router-id <r:IP>", no=True)
def _(s, no, r):
    if isinstance(s.proc, SimpleProcess):
        return _store(s, no, f"eigrp router-id {r}")
    p = osp(s)
    p.router_id = None if no else r
    if s.net.ospf_nbrs.get(s.dev_name) and p.active_rid not in (None, p.router_id):
        return "% OSPF: Reload or use \"clear ip ospf process\" command, for this to take effect"
    p.active_rid = None


@cmd("router", "passive-interface <i:IF>", no=True)
def _(s, no, i):
    if isinstance(s.proc, SimpleProcess):
        need_if(s, i)
        if "passive-interface default" in s.proc.lines:
            return _store(s, not no, f"no passive-interface {i}")
        return _store(s, no, f"passive-interface {i}")
    p = osp(s)
    need_if(s, i)
    if p.passive_default:
        (p.active_ifs.add if no else p.active_ifs.discard)(i)
    else:
        (p.passive.discard if no else p.passive.add)(i)


@cmd("router", "passive-interface default", no=True)
def _(s, no):
    if isinstance(s.proc, SimpleProcess):
        s.proc.lines[:] = [x for x in s.proc.lines if not x.startswith(("passive-interface ", "no passive-interface "))]
        return None if no else _store(s, False, "passive-interface default")
    p = osp(s)
    p.passive_default = not no
    p.active_ifs, p.passive = set(), set()


@cmd("router", "default-information originate", "default-information originate always", no=True)
def _(s, no):
    return None


def _dio():
    for c in CMDS:
        if c.toks[:1] == ["default-information"]:
            kind = "always" if c.toks[-1] == "always" else "normal"

            def fn(s, neg, kind=kind):
                if isinstance(s.proc, SimpleProcess):
                    return _store(s, neg, "default-information originate")
                osp(s).default_originate = None if neg else kind
            c.fn = fn


_dio()


@cmd("router", "auto-cost reference-bandwidth <n:INT>", no=True)
def _(s, no, n):
    osp(s).ref_bw = 100 if no else int(n)
    if not no and not s.quiet:
        return "% OSPF: Reference bandwidth is changed.\n        Please ensure reference bandwidth is consistent across all routers."


@cmd("router", "distance <n:INT>", no=True)
def _(s, no, n):
    if isinstance(s.proc, SimpleProcess):
        s.proc.lines[:] = [x for x in s.proc.lines if not x.startswith("distance ")]
        return _store(s, no, f"distance {n}")
    osp(s).distance = 110 if no else int(n)


@cmd("router", "maximum-paths <n:INT>", no=True)
def _(s, no, n):
    if isinstance(s.proc, SimpleProcess):
        s.proc.lines[:] = [x for x in s.proc.lines if not x.startswith("maximum-paths ")]
        return _store(s, no, f"maximum-paths {n}")
    osp(s).max_paths = 4 if no else int(n)


@cmd("router", "shutdown", no=True)
def _(s, no):
    osp(s).shutdown = not no


@cmd("router", "version <n:INT>", "auto-summary", "variance <n:INT>", "eigrp router-id <n:IP>", no=True)
def _(s, no, n=""):
    return None


def _rip():
    for c in CMDS:
        if c.toks[0] in ("version", "auto-summary", "variance", "eigrp") and "router" in c.modes:
            base = " ".join(t for t in c.toks if t[0] != "<")

            def fn(s, neg, base=base, n=""):
                if not isinstance(s.proc, SimpleProcess):
                    raise CliError(INVALID)
                if base == "auto-summary":
                    s.proc.lines[:] = [x for x in s.proc.lines if x not in ("auto-summary", "no auto-summary")]
                    return _store(s, False, "no auto-summary" if neg else "auto-summary")
                if base == "version" and (s.proc.kind != "rip" or n not in ("1", "2")):
                    raise CliError(INVALID)
                if base == "version":
                    s.proc.lines[:] = [x for x in s.proc.lines if not x.startswith("version ")]
                if base == "variance" and (s.proc.kind != "eigrp" or not 1 <= int(n) <= 128):
                    raise CliError(INVALID)
                if base == "variance":
                    s.proc.lines[:] = [x for x in s.proc.lines if not x.startswith("variance ")]
                _store(s, neg, f"{base} {n}".strip())
            c.fn = fn


_rip()
