"""Device and interface state for the ZainSim deterministic network simulator.

This is NOT Cisco IOS. It is a purpose-built model of the subset of IOS
behaviour needed by the CCNA curriculum in scope (see ARCHITECTURE.md).
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

IF_TYPES = [
    ("GigabitEthernet", "Gi", 1000), ("FastEthernet", "Fa", 100), ("Ethernet", "Et", 10),
    ("TenGigabitEthernet", "Te", 10000), ("Serial", "Se", 1.544),
    ("Loopback", "Lo", 8000), ("Vlan", "Vl", 1000), ("Port-channel", "Po", 1000),
]
IF_BW = {n: bw for n, _, bw in IF_TYPES}
IF_SHORT = {n: s for n, s, _ in IF_TYPES}
_IF_RE = re.compile(r"^([A-Za-z-]+)\s*(\d+(?:/\d+)*(?:\.\d+)?)$")


def parse_ifname(text: str) -> str | None:
    """Normalise 'g0/1', 'Gig 0/1', 'vlan10' ... to the long canonical name."""
    m = _IF_RE.match(text.strip())
    if not m:
        return None
    pre, num = m.group(1).lower(), m.group(2)
    hits = [n for n, _, _ in IF_TYPES if n.lower().startswith(pre)]
    if pre == "po":
        hits = ["Port-channel"]
    if pre in ("e", "et", "eth"):
        hits = ["Ethernet"]
    if not hits:
        return None
    return hits[0] + num


def if_type(name: str) -> str:
    return re.match(r"[A-Za-z-]+", name).group(0)


def if_num(name: str) -> str:
    return name[len(if_type(name)):]


def short(name: str) -> str:
    return IF_SHORT[if_type(name)] + if_num(name)


def if_key(name: str):
    order = ["Vlan", "Port-channel"]
    t = if_type(name)
    nums = [int(x) for x in re.split(r"[/.]", if_num(name))]
    base = 2 if t == "Loopback" else 3 if t in order else 1
    return (base, t, nums)


@dataclass
class HsrpGroup:
    vip: str | None = None
    priority: int = 100
    preempt: bool = False


@dataclass
class Interface:
    name: str
    mac: str
    shutdown: bool = False
    description: str = ""
    ip: str | None = None
    plen: int = 0
    # switching
    switchport: bool = False
    mode: str = "dynamic auto"  # access | trunk | dynamic auto | dynamic desirable
    access_vlan: int = 1
    allowed: set[int] | None = None  # None == all
    native: int = 1
    encap: str = "negotiate"
    nonegotiate: bool = False
    channel: tuple[int, str] | None = None
    channel_protocol: str | None = None
    portfast: bool = False
    bpduguard: bool = False
    stp_cost: dict[int, int] = field(default_factory=dict)  # key 0 == all vlans
    stp_prio: dict[int, int] = field(default_factory=dict)
    err_disabled: str | None = None
    # L1
    speed: str = "auto"
    duplex: str = "auto"
    bandwidth: int | None = None  # kbps override
    mtu: int = 1500
    # router
    dot1q: int | None = None
    dot1q_native: bool = False
    wan_encap: str = "hdlc"
    clock_rate: int | None = None
    ospf_area: tuple[int, int] | None = None
    ospf_cost: int | None = None
    ospf_priority: int = 1
    ospf_hello: int | None = None
    ospf_dead: int | None = None
    ospf_net: str | None = None
    hsrp: dict[int, HsrpGroup] = field(default_factory=dict)
    hsrp_version: int = 1
    # operational (recomputed by the engine)
    link: bool = False
    proto: bool = False
    oper_mode: str = "down"  # access | trunk | routed | down
    bundle: str = ""  # P | s | I | D for members
    inconsistent: set[int] = field(default_factory=set)

    @property
    def type(self) -> str:
        return if_type(self.name)

    @property
    def is_phys(self) -> bool:
        return self.type not in ("Loopback", "Vlan", "Port-channel") and "." not in self.name

    @property
    def bw_kbps(self) -> int:
        if self.bandwidth:
            return self.bandwidth
        base = IF_BW[self.type]
        if self.speed.isdigit() and self.is_phys:
            base = min(base, int(self.speed)) if self.type != "Serial" else base
        return int(base * 1000)

    @property
    def net(self) -> ipaddress.IPv4Network | None:
        return ipaddress.ip_network(f"{self.ip}/{self.plen}", strict=False) if self.ip else None

    def allows(self, vlan: int) -> bool:
        return self.allowed is None or vlan in self.allowed

    @property
    def status(self) -> str:
        if self.shutdown:
            return "administratively down"
        if self.err_disabled:
            return "down"
        return "up" if self.link else "down"


@dataclass
class Vlan:
    id: int
    name: str
    shutdown: bool = False


@dataclass
class StaticRoute:
    net: ipaddress.IPv4Network
    next_hop: str | None
    exit_if: str | None
    ad: int = 1


@dataclass
class OspfProcess:
    pid: int
    router_id: str | None = None
    active_rid: str | None = None
    networks: list[tuple[str, str, int]] = field(default_factory=list)  # addr, wildcard, area
    passive: set[str] = field(default_factory=set)
    passive_default: bool = False
    active_ifs: set[str] = field(default_factory=set)
    default_originate: str | None = None  # None | normal | always
    ref_bw: int = 100
    shutdown: bool = False
    distance: int = 110
    max_paths: int = 4

    def is_passive(self, name: str) -> bool:
        return name not in self.active_ifs if self.passive_default else name in self.passive


@dataclass
class SimpleProcess:
    """RIP / EIGRP: configuration is stored and displayed but not computed."""
    kind: str
    asn: int = 0
    lines: list[str] = field(default_factory=list)


class Device:
    def __init__(self, name: str, kind: str, mac_base: str, interfaces: list[str], needs_encap=False):
        self.name = name
        self.hostname = name
        self.kind = kind  # router | switch | l3switch | pc
        self.needs_encap = needs_encap
        self.mac_base = mac_base  # 'aaaa.bbbb.cc00'
        self.interfaces: dict[str, Interface] = {}
        self.vlans: dict[int, Vlan] = {}
        self.static: list[StaticRoute] = []
        self.ospf: dict[int, OspfProcess] = {}
        self.simple: list[SimpleProcess] = []
        self.ip_routing = kind == "router"
        self.default_gateway: str | None = None
        self.enable_secret: str | None = None
        self.enable_password: str | None = None
        self.pw_encrypt = False
        self.banner: str | None = None
        self.console: list[str] = []
        self.vty: list[str] = []
        self.stp_mode = "pvst"
        self.stp_prio: dict[int, int] = {}
        self.stp_disabled: set[int] = set()
        self.stp_hello: dict[int, int] = {}
        self.stp_fwd: dict[int, int] = {}
        self.stp_maxage: dict[int, int] = {}
        self.portfast_default = False
        self.bpduguard_default = False
        self.ec_lb = "src-mac"
        self.startup: str | None = None
        self.mac_table: dict[tuple[int, str], str] = {}
        self.arp: dict[str, tuple[str, str]] = {}
        self._n = 0
        for i in interfaces:
            self.add_if(i)
        if self.is_switch:
            self.vlans[1] = Vlan(1, "default")

    @property
    def is_switch(self):
        return self.kind in ("switch", "l3switch")

    def add_if(self, name: str) -> Interface:
        head, tail = self.mac_base[:-2], int(self.mac_base[-2:], 16)
        t = if_type(name)
        if "." in name:
            mac = self.interfaces[name.split(".")[0]].mac
        else:
            self._n += 1
            mac = f"{head}{(tail + self._n) % 256:02x}"
        f = Interface(name, mac)
        if t in ("Vlan", "Port-channel", "Loopback"):
            f.shutdown = t == "Vlan"
        if self.is_switch and t in ("GigabitEthernet", "FastEthernet", "Ethernet", "TenGigabitEthernet", "Port-channel"):
            f.switchport = True
        elif self.kind == "router" and f.is_phys:
            f.shutdown = True
        self.interfaces[name] = f
        return f

    def sorted_ifs(self) -> list[Interface]:
        return [self.interfaces[k] for k in sorted(self.interfaces, key=if_key)]

    @property
    def base_mac(self):
        return self.mac_base

    def bridge_prio(self, vlan: int) -> int:
        return self.stp_prio.get(vlan, 32768) + vlan

    def port_id(self, port: Interface, vlan: int) -> tuple[int, int]:
        names = [i.name for i in self.sorted_ifs() if i.is_phys]
        num = names.index(port.name) + 1 if port.name in names else 64 + int(if_num(port.name))
        return (port.stp_prio.get(vlan, port.stp_prio.get(0, 128)), num)


def mask_to_plen(mask: str) -> int | None:
    try:
        v = int(ipaddress.IPv4Address(mask))
    except ValueError:
        return None
    b = f"{v:032b}"
    return b.count("1") if "01" not in b else None


def plen_to_mask(p: int) -> str:
    return str(ipaddress.ip_network(f"0.0.0.0/{p}").netmask)


def vlan_list(text: str) -> set[int] | None:
    out: set[int] = set()
    for part in text.split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part.strip())
        if not m:
            return None
        a, b = int(m[1]), int(m[2] or m[1])
        if not (1 <= a <= b <= 4094):
            return None
        out |= set(range(a, b + 1))
    return out


def fmt_vlans(vs) -> str:
    vs = sorted(vs)
    if not vs:
        return "none"
    out, i = [], 0
    while i < len(vs):
        j = i
        while j + 1 < len(vs) and vs[j + 1] == vs[j] + 1:
            j += 1
        out.append(str(vs[i]) if i == j else f"{vs[i]}-{vs[j]}")
        i = j + 1
    return ",".join(out)
