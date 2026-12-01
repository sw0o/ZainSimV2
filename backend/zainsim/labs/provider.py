"""Lab Engine abstraction. Providers must declare whether they run authentic
network operating systems; the UI displays that declaration verbatim."""
from __future__ import annotations

import os
import shutil
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass

from ..netsim.cli import Session, complete, help_for
from ..netsim.engine import Network
from ..config import SIM_SPEED
from .checks import run_checks


def replay_prompts(topology, history) -> list[str]:
    """The prompt each recorded command was typed at (e.g. R1#, R1(config)#), found by replaying the commands
    on a fresh copy of the lab. Used to show earlier commands after a reload the way IOS echoes them."""
    net = Network.build(topology)
    ss = {n: Session(net, n) for n in net.devices}
    out = []
    for dev, line in history:
        s = ss.get(dev)
        out.append(s.prompt if s else "")
        if s:
            s.execute(line)
    return out


@dataclass
class Capability:
    provider: str
    title: str
    authentic: bool
    available: bool
    detail: str
    features: list[str]
    limitations: list[str]


class LabProvider(ABC):
    name = "abstract"

    @abstractmethod
    def capability(self) -> Capability: ...
    @abstractmethod
    def create(self, key: str, topology: dict, history: list[tuple[str, str]]) -> None:
        """Create the lab, load the topology, initialise devices; replay history when resuming."""
    @abstractmethod
    def exists(self, key: str) -> bool: ...
    @abstractmethod
    def prompt(self, key: str, device: str) -> str: ...
    @abstractmethod
    def execute(self, key: str, device: str, line: str) -> dict: ...
    @abstractmethod
    def capture(self, key: str) -> dict: ...
    @abstractmethod
    def validate(self, key: str, checks: list[dict]) -> list[dict]: ...
    @abstractmethod
    def destroy(self, key: str) -> None: ...


class SimProvider(LabProvider):
    """In-process deterministic simulator. State is event-sourced: the lab can be
    rebuilt at any time from its topology and the recorded command history."""
    name = "zainsim"
    MAX = 64

    MAX_STEP = 900  # seconds of real idle time applied to the simulated clock at once

    def __init__(self, clock=time.monotonic):
        self._labs: dict[str, tuple[Network, dict[str, Session]]] = {}
        self._seen: dict[str, float] = {}
        self.clock = clock

    def tick(self, key):
        """Advance the lab's simulated clock by the real time since it was last used,
        so protocol timers (STP forward delay, dead/hold/invalid timers) run in real time."""
        now = self.clock()
        last = self._seen.get(key, now)
        self._seen[key] = now
        self._labs[key][0].advance(min(max(now - last, 0.0) * SIM_SPEED, self.MAX_STEP))

    def capability(self):
        return Capability(
            "zainsim", "ZainSim deterministic training simulator", False, True,
            "Limited simulation. Commands are parsed by ZainSim and evaluated against a purpose-built network model. No Cisco software is executed.",
            ["Interfaces and IPv4 addressing", "VLANs, access ports, 802.1Q trunks, DTP outcome, native VLAN mismatch", "Per-VLAN STP/RSTP roles, states and costs, PortFast, BPDU Guard", "STP timers: listening and learning (forward delay), max age after indirect failures; Rapid PVST+ and PortFast skip them",
             "EtherChannel (LACP, PAgP, static; Layer 2 and Layer 3)", "Router-on-a-stick, SVIs, routed ports", "Static, default and floating static routes, longest prefix match, proxy ARP",
             "Single-area OSPFv2: neighbours, DR/BDR, cost, passive interfaces, default origination, adjacency states while forming, dead timer",
             "RIPv1/v2: hop count, split horizon, auto-summary, passive interfaces, default origination, ECMP, invalid timer",
             "EIGRP: neighbours, composite metric, feasible distance, successors and feasible successors, variance, passive interfaces, hold timer", "HSRP v1/v2 roles, preemption, failover", "ping, traceroute, ARP and MAC learning, show commands"],
            ["Timers run on a simulated clock driven by real time between commands; a lab rebuilt after a restart, and grading, use the converged state",
             "RIP holddown and the EIGRP query process (DUAL active state) are not modelled; EIGRP auto-summary does not install a Null0 route",
             "OSPF and RIP keep routes from a silent neighbour only on the directly attached router while the dead/invalid timer runs",
             "No VTP, CDP, ACL, NAT, DHCP or IPv6", "Spanning tree is always computed loop-free per VLAN; broadcast storms are not simulated",
             "Multi-area OSPF route types are not modelled", "Line and enable passwords are stored but not prompted for"])

    def create(self, key, topology, history=()):
        net = Network.build(topology)
        ss = {n: Session(net, n) for n in net.devices}
        self._labs[key] = (net, ss)
        for dev, line in history:
            ss[dev].execute(line)
        if history:
            net.settle()  # a rebuilt lab resumes converged: the recorded commands are in the past
        self._seen[key] = self.clock()
        while len(self._labs) > self.MAX:
            k = next(iter(self._labs))
            self._labs.pop(k)
            self._seen.pop(k, None)

    def exists(self, key):
        return key in self._labs

    def net(self, key):
        return self._labs[key][0]

    def prompt(self, key, device):
        return self._labs[key][1][device].prompt

    def execute(self, key, device, line):
        self.tick(key)
        self._labs[key][0].ensure()
        s = self._labs[key][1][device]
        out = s.execute(line)
        return {"output": out, "prompt": s.prompt}

    def help(self, key, device, text):
        return help_for(self._labs[key][1][device].mode, text)

    def complete(self, key, device, text):
        return complete(self._labs[key][1][device].mode, text)

    def capture(self, key):
        net = self._labs[key][0].clone()
        net.settle()  # evidence shows the converged state that grading used
        st = {}
        for n, d in net.devices.items():
            st[n] = {"interfaces": {f.name: {"status": f.status, "protocol": "up" if f.proto else "down", "ip": f"{f.ip}/{f.plen}" if f.ip else None,
                                             "mode": f.oper_mode, "err": f.err_disabled} for f in d.sorted_ifs()}}
        return st

    def links(self, key):
        self.tick(key)
        net, _ = self._labs[key]
        net.ensure()
        return [{"a": a, "ai": ai, "b": b, "bi": bi, "up": net.ifc(a, ai).link and net.ifc(b, bi).link} for a, ai, b, bi in net.links]

    def validate(self, key, checks):
        return run_checks(self.net(key), checks)

    def destroy(self, key):
        self._labs.pop(key, None)
        self._seen.pop(key, None)


class Gns3Provider(LabProvider):
    """Detection only. Running real IOS needs a GNS3 server and images the user is licensed to use."""
    name = "gns3"

    def capability(self):
        url = os.environ.get("ZAINSIM_GNS3_URL", "http://127.0.0.1:3080")
        found = shutil.which("gns3server") is not None
        try:
            with urllib.request.urlopen(url + "/v2/version", timeout=0.5) as r:
                reach = r.status == 200
        except Exception:
            reach = False
        return Capability("gns3", "GNS3 server", True, False,
                          f"gns3server installed: {'yes' if found else 'no'}. Server reachable at {url}: {'yes' if reach else 'no'}. Adapter status: detection only, not implemented for grading.",
                          [], ["Requires a GNS3 server and Cisco IOS/IOSv images supplied and licensed by the user", "x86 IOSv images need emulation on Apple Silicon; 8 GB of memory is marginal"])

    def _na(self, *a, **k):
        raise RuntimeError("GNS3 provider is not available")
    create = exists = prompt = execute = capture = validate = destroy = _na


class CmlProvider(Gns3Provider):
    name = "cml"

    def capability(self):
        return Capability("cml", "Cisco Modeling Labs", True, False,
                          "Not available. CML is licensed software that runs on x86-64 hosts; it cannot run natively on Apple Silicon. A remote CML server would be required. Adapter not implemented.",
                          [], ["Paid licence or a CML-Free registration", "Remote x86-64 host"])


SIM = SimProvider()
PROVIDERS: dict[str, LabProvider] = {"zainsim": SIM, "gns3": Gns3Provider(), "cml": CmlProvider()}


def capabilities() -> list[dict]:
    return [asdict(p.capability()) for p in PROVIDERS.values()]
