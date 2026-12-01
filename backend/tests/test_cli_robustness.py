"""Simulator CLI robustness: no command line may crash the session.

Every registered command pattern is expanded with sample arguments (valid, boundary and
out-of-range values) and executed from each mode it belongs to, reached the way a learner
would reach it. Session.execute must always return text; IOS-style errors are fine, a
Python exception is a bug (it becomes a 500 on /lab/exec)."""
import itertools

import pytest
from zainsim.netsim.cli import CMDS, Session
from zainsim.netsim.engine import Network

TOPO = {"devices": {
    "R1": {"kind": "router", "interfaces": ["g0/0", "g0/1"]},
    "S1": {"kind": "switch", "interfaces": ["f0/1", "f0/2", "g0/1"]},
    "PC1": {"kind": "pc", "interfaces": ["eth0"]},
}}

SAMPLES = {
    "IP": ["10.0.0.1", "0.0.0.0", "255.255.255.255"],
    "MASK": ["255.255.255.0", "255.255.255.255", "0.0.0.0"],
    "WILD": ["0.0.0.255", "255.255.255.255"],
    "INT": ["0", "1", "1002", "4095", "99999"],
    "WORD": ["x", "1"],
    "LINE": ["hello world", "g0/0 - 1"],
    "IF": ["g0/0", "g0/1", "f0/1", "vlan10", "lo0", "g0/0.10"],
    "VLANS": ["1", "10", "1002", "1-5", "10,20", "4094"],
}

EN = ["enable", "configure terminal"]
ENTRY = {
    "exec": {"R1": [[]], "S1": [[]]},
    "priv": {"R1": [["enable"]], "S1": [["enable"]]},
    "config": {"R1": [EN], "S1": [EN]},
    "if": {"R1": [EN + ["interface g0/0"], EN + ["interface g0/0.10"], EN + ["interface lo0"]],
           "S1": [EN + ["interface f0/1"], EN + ["interface vlan 10"]]},
    "range": {"S1": [EN + ["interface range f0/1 - 2"]]},
    "vlan": {"S1": [EN + ["vlan 10"]]},
    "router": {"R1": [EN + ["router ospf 1"], EN + ["router rip"], EN + ["router eigrp 100"]]},
    "line": {"R1": [EN + ["line vty 0 4"], EN + ["line console 0"]]},
    "pc": {"PC1": [[]]},
}
MAX_COMBOS = 12


def lines_for(c):
    slots = [SAMPLES[t[1:-1].split(":")[1]] if t[0] == "<" else [t] for t in c.toks]
    for combo in itertools.islice(itertools.product(*slots), MAX_COMBOS):
        yield " ".join(combo)
        if c.no:
            yield "no " + " ".join(combo)


def cases():
    seen = set()
    for c in CMDS:
        for mode in c.modes:
            for dev, entries in ENTRY.get(mode, {}).items():
                key = (c.help, mode, dev)
                if key not in seen:
                    seen.add(key)
                    yield pytest.param(c, mode, dev, entries, id=f"{mode}-{dev}-{c.help}")


@pytest.mark.parametrize(("c", "mode", "dev", "entries"), list(cases()))
def test_command_never_raises(c, mode, dev, entries):
    for entry in entries:
        for line in lines_for(c):
            n = Network.build(TOPO)
            s = Session(n, dev)
            for e in entry:
                s.execute(e)
            assert s.mode == mode, f"entry {entry} did not reach {mode} on {dev}"
            try:
                out = s.execute(line)
                n.ensure()
            except Exception as exc:  # pragma: no cover - failure path
                pytest.fail(f"{dev} {mode} {line!r} raised {type(exc).__name__}: {exc}")
            assert isinstance(out, str)


def test_reserved_vlan_gives_ios_error_not_crash():
    n = Network.build(TOPO)
    s = Session(n, "S1")
    for e in EN:
        s.execute(e)
    assert s.execute("vlan 1002") == "%Default VLAN 1002 may not be created."
    assert s.execute("no vlan 1") == "%Default VLAN 1 may not be deleted."
    assert s.mode == "config"


def test_help_and_completion_never_raise():
    from zainsim.netsim.cli import complete, help_for
    for mode in ENTRY:
        for text in ["", "s", "sh", "show ", "show ip ", "no ", "no s", "int", "interface ", "x y z", "do sh"]:
            assert isinstance(help_for(mode, text), str)
            assert isinstance(complete(mode, text), str)
