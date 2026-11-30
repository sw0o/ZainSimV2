"""Protocol timers (STP, OSPF, EIGRP, RIP) and RIP/EIGRP route computation."""
from zainsim.labs.checks import run_checks
from zainsim.labs.provider import SimProvider
from zainsim.netsim.cli import Session
from zainsim.netsim.engine import Network


def cfg(n, d, text):
    s = Session(n, d)
    s.mode = "config"
    out = [s.execute(x.strip()) for x in text.split(";")]
    n.ensure()
    return out


def show(n, d, line):
    s = Session(n, d)
    s.mode = "priv"
    return s.execute(line)


def tick(n, sec):
    n.advance(sec)
    n.ensure()


def ring(mode="pvst"):
    sw = lambda extra=(): {"kind": "switch", "interfaces": ["g0/1", "g0/2", "g0/3"], "config": [f"spanning-tree mode {mode}", *extra]}
    return Network.build({"devices": {"SW1": sw(["spanning-tree vlan 1 priority 4096"]), "SW2": sw(), "SW3": sw()},
                          "links": [["SW1", "g0/1", "SW2", "g0/1"], ["SW1", "g0/2", "SW3", "g0/1"], ["SW2", "g0/2", "SW3", "g0/2"]]})


def state(n, d, p):
    return n.stp[d][1].ports[f"GigabitEthernet{p}"].state


# ---------------------------------------------------------------- STP
def test_lab_starts_converged():
    n = ring()
    assert state(n, "SW3", "0/2") == "BLK" and state(n, "SW2", "0/2") == "FWD" and state(n, "SW3", "0/1") == "FWD"


def test_indirect_failure_takes_max_age_plus_two_forward_delays():
    n = ring()
    cfg(n, "SW1", "int g0/1;shutdown")  # SW3 still has its root port: indirect failure
    seen = []
    for t in (0, 19, 2, 13, 2, 13, 2):  # 0 19 21 34 36 49 51 s
        tick(n, t)
        seen.append(state(n, "SW3", "0/2"))
    assert seen == ["BLK", "BLK", "LIS", "LIS", "LRN", "LRN", "FWD"]


def test_direct_failure_skips_max_age():
    n = ring()
    cfg(n, "SW1", "int g0/2;shutdown")  # SW3 loses its root port: the alternate port takes over at once
    assert n.stp["SW3"][1].ports["GigabitEthernet0/2"].role == "Root" and state(n, "SW3", "0/2") == "LIS"
    tick(n, 15)
    assert state(n, "SW3", "0/2") == "LRN"
    tick(n, 15)
    assert state(n, "SW3", "0/2") == "FWD"
    assert "Max Age 20 sec  Forward Delay 15 sec" in show(n, "SW3", "show spanning-tree")


def test_forward_time_from_root_and_new_link_listens():
    n = ring()
    cfg(n, "SW1", "spanning-tree vlan 1 forward-time 4")
    assert "spanning-tree vlan 1 forward-time 4" in show(n, "SW1", "show running-config")
    cfg(n, "SW1", "int g0/3;shutdown")
    cfg(n, "SW2", "int g0/3;shutdown")
    n2 = Network.build({"devices": {"A": {"kind": "switch", "interfaces": ["g0/1"], "config": ["spanning-tree vlan 1 priority 0", "spanning-tree vlan 1 forward-time 4"]},
                                    "B": {"kind": "switch", "interfaces": ["g0/1"]}}, "links": [["A", "g0/1", "B", "g0/1"]]})
    cfg(n2, "B", "int g0/1;shutdown")
    cfg(n2, "B", "int g0/1;no shutdown")
    assert n2.stp["B"][1].ports["GigabitEthernet0/1"].state == "LIS"
    tick(n2, 4)
    assert n2.stp["B"][1].ports["GigabitEthernet0/1"].state == "LRN"
    tick(n2, 4)
    assert n2.stp["B"][1].ports["GigabitEthernet0/1"].state == "FWD"
    assert "% Invalid forward delay" in cfg(n2, "A", "spanning-tree vlan 1 forward-time 99")[0]


def test_rapid_pvst_and_portfast_forward_at_once():
    n = ring("rapid-pvst")
    cfg(n, "SW1", "int g0/1;shutdown")
    assert state(n, "SW3", "0/2") == "FWD"
    pc = {"devices": {"S": {"kind": "switch", "interfaces": ["g0/1"], "config": ["int g0/1", "switchport mode access", "spanning-tree portfast"]},
                      "PC": {"kind": "pc", "interfaces": ["eth0"], "ip": "10.0.0.1/24"}}, "links": [["S", "g0/1", "PC", "eth0"]]}
    n = Network.build(pc)
    cfg(n, "S", "int g0/1;shutdown;no shutdown")
    assert n.stp["S"][1].ports["GigabitEthernet0/1"].state == "FWD"


def test_listening_port_drops_traffic_but_grading_uses_converged_state():
    topo = {"devices": {"S": {"kind": "switch", "interfaces": ["g0/1", "g0/2"]},
                        "PC1": {"kind": "pc", "interfaces": ["eth0"], "ip": "10.0.0.1/24"},
                        "PC2": {"kind": "pc", "interfaces": ["eth0"], "ip": "10.0.0.2/24"}},
            "links": [["S", "g0/1", "PC1", "eth0"], ["S", "g0/2", "PC2", "eth0"]]}
    n = Network.build(topo)
    assert n.ping("PC1", "10.0.0.2")[0]
    cfg(n, "S", "int g0/2;shutdown")
    cfg(n, "S", "int g0/2;no shutdown")
    assert not n.ping("PC1", "10.0.0.2")[0]
    chk = [{"id": "p", "desc": "ping", "kind": "ping", "from": "PC1", "to": "10.0.0.2"}]
    assert run_checks(n, chk)[0]["passed"]
    assert not n.ping("PC1", "10.0.0.2")[0]  # grading did not change the live lab
    tick(n, 30)
    assert n.ping("PC1", "10.0.0.2")[0]


def test_provider_runs_timers_on_real_time():
    t = [1000.0]
    p = SimProvider(clock=lambda: t[0])
    topo = {"devices": {"A": {"kind": "switch", "interfaces": ["g0/1"], "config": ["spanning-tree vlan 1 priority 0"]},
                        "B": {"kind": "switch", "interfaces": ["g0/1"]}}, "links": [["A", "g0/1", "B", "g0/1"]]}
    p.create("k", topo)
    for ln in ("enable", "configure terminal", "interface g0/1", "shutdown", "no shutdown", "end"):
        p.execute("k", "B", ln)
    assert "LIS" in p.execute("k", "B", "show spanning-tree")["output"]
    t[0] += 16
    assert "LRN" in p.execute("k", "B", "show spanning-tree")["output"]
    t[0] += 15
    assert "FWD" in p.execute("k", "B", "show spanning-tree")["output"]
    p.create("k2", topo, [("B", "enable"), ("B", "configure terminal"), ("B", "interface g0/1"), ("B", "shutdown"), ("B", "no shutdown")])
    assert p.net("k2").stp["B"][1].ports["GigabitEthernet0/1"].state == "FWD"  # a replayed lab resumes converged


# ---------------------------------------------------------------- RIP / EIGRP topologies
def rtr(ifs, addrs, proto):
    c = []
    for i, a in zip(ifs, addrs):
        c += [f"int {i}", f"ip address {a} " + ("255.255.255.255" if i.startswith("lo") else "255.255.255.0"), "no shut"]
    return {"kind": "router", "interfaces": ifs, "config": c + proto}


def square(proto, r1_extra=(), r3_fast=True):
    """R1-R2-R4 over gigabit, R1-R3-R4 with a FastEthernet first hop. R4 has 4.4.4.4/32."""
    p = lambda extra=(): list(proto) + list(extra)
    return Network.build({"devices": {
        "R1": rtr(["g0/0", "f0/1" if r3_fast else "g0/1"], ["10.0.12.1", "10.0.13.1"], p(r1_extra)),
        "R2": rtr(["g0/0", "g0/1"], ["10.0.12.2", "10.0.24.2"], p()),
        "R3": rtr(["g0/0", "g0/1"], ["10.0.13.3", "10.0.34.3"], p()),
        "R4": rtr(["g0/0", "g0/1", "lo0"], ["10.0.24.4", "10.0.34.4", "4.4.4.4"], p())},
        "links": [["R1", "g0/0", "R2", "g0/0"], ["R1", "f0/1" if r3_fast else "g0/1", "R3", "g0/0"], ["R2", "g0/1", "R4", "g0/0"], ["R3", "g0/1", "R4", "g0/1"]]})


RIP = ["router rip", "version 2", "no auto-summary", "network 10.0.0.0", "network 4.0.0.0"]
EIGRP = ["router eigrp 100", "network 10.0.0.0 0.255.255.255", "network 4.4.4.4 0.0.0.0"]


def test_rip_hop_count_ecmp_and_show():
    n = square(RIP)
    r = n.lookup("R1", "4.4.4.4")
    assert r.code == "R" and r.ad == 120 and r.metric == 2 and {h[0] for h in r.hops} == {"10.0.12.2", "10.0.13.3"}
    assert n.lookup("R1", "10.0.24.9").metric == 1
    out = show(n, "R1", "show ip route rip")
    assert "R        4.4.4.4/32 [120/2] via 10.0.12.2, 00:00:00, GigabitEthernet0/0" in out and "10.0.12.0" not in out.split("subnets")[-1].split("R ")[0]
    proto = show(n, "R1", "show ip protocols")
    assert "Sending updates every 30 seconds" in proto and "send version 2, receive version 2" in proto and "10.0.12.2" in proto
    assert "network 10.0.0.0" in show(n, "R1", "show running-config")
    assert n.ping("R1", "4.4.4.4")[0]


def test_rip_version_mismatch_passive_and_default_route():
    n = square(RIP)
    cfg(n, "R4", "router rip;version 1")
    assert n.lookup("R1", "4.4.4.4")  # R2 and R3 ignore R4's v1 updates: the route ages out
    tick(n, 180)
    assert n.lookup("R1", "4.4.4.4") is None
    cfg(n, "R4", "router rip;version 2;passive-interface g0/0")
    tick(n, 1)
    r = n.lookup("R1", "4.4.4.4")
    assert r.metric == 2 and [h[0] for h in r.hops] == ["10.0.13.3"]
    cfg(n, "R4", "router rip;default-information originate")
    z = n.lookup("R1", "8.8.8.8")
    assert z and z.code == "R*" and "Gateway of last resort is 10.0.13.3" in show(n, "R1", "show ip route")


def test_rip_auto_summary_advertises_classful_network():
    proto = ["router rip", "version 2", "network 172.16.0.0", "network 10.0.0.0"]
    n = Network.build({"devices": {
        "R1": rtr(["g0/0"], ["10.0.0.1"], proto),
        "R2": rtr(["g0/0", "lo0"], ["10.0.0.2", "172.16.5.1"], proto)}, "links": [["R1", "g0/0", "R2", "g0/0"]]})
    assert str(n.lookup("R1", "172.16.5.1").net) == "172.16.0.0/16"
    cfg(n, "R2", "router rip;no auto-summary")
    assert str(n.lookup("R1", "172.16.5.1").net) == "172.16.5.1/32"
    assert "Automatic network summarization is not in effect" in show(n, "R2", "show ip protocols")


def test_eigrp_metric_successor_feasible_successor_and_variance():
    n = square(EIGRP)
    r = n.lookup("R1", "4.4.4.4")
    assert r.code == "D" and r.ad == 90 and r.metric == 131072 and [h[0] for h in r.hops] == ["10.0.12.2"]
    topo = show(n, "R1", "show ip eigrp topology")
    assert "P 4.4.4.4/32, 1 successors, FD is 131072" in topo
    assert "via 10.0.12.2 (131072/130816)" in topo and "via 10.0.13.3 (156416/130816)" in topo  # RD 130816 < FD: feasible successor
    cfg(n, "R1", "router eigrp 100;variance 2")
    assert {h[0] for h in n.lookup("R1", "4.4.4.4").hops} == {"10.0.12.2", "10.0.13.3"}
    assert "Maximum metric variance 2" in show(n, "R1", "show ip protocols")
    nb = show(n, "R1", "show ip eigrp neighbors")
    assert "10.0.12.2" in nb and "10.0.13.3" in nb


def test_eigrp_neighbour_rules():
    n = square(EIGRP)
    cfg(n, "R2", "no router eigrp 100;router eigrp 200;network 10.0.0.0 0.255.255.255")
    assert "10.0.12.2" not in show(n, "R1", "show ip eigrp neighbors")
    assert [h[0] for h in n.lookup("R1", "4.4.4.4").hops] == ["10.0.13.3"]
    cfg(n, "R1", "router eigrp 100;passive-interface f0/1")
    assert n.lookup("R1", "4.4.4.4") is None and show(n, "R1", "show ip eigrp interfaces").count("Fa0/1") == 0


def test_eigrp_beats_rip_and_ospf_by_distance():
    n = square(EIGRP + RIP)
    assert n.lookup("R1", "4.4.4.4").code == "D"
    cfg(n, "R1", "no router eigrp 100")
    assert n.lookup("R1", "4.4.4.4").code == "R"


# ---------------------------------------------------------------- neighbour timers
def lan(proto):
    sw = {"kind": "switch", "interfaces": ["g0/1", "g0/2"], "config": ["spanning-tree portfast default", "int range g0/1 - 2", "switchport mode access"]}
    return Network.build({"devices": {"R1": rtr(["g0/0"], ["10.0.0.1"], proto), "R2": rtr(["g0/0", "lo0"], ["10.0.0.2", "2.2.2.2"], proto), "S": sw},
                          "links": [["R1", "g0/0", "S", "g0/1"], ["R2", "g0/0", "S", "g0/2"]]})


def silent_neighbour(proto, hold, cut=("R2", "int g0/0;shutdown")):
    n = lan(proto)
    assert n.lookup("R1", "2.2.2.2")
    cfg(n, *cut)  # R1's own link stays up behind the switch
    tick(n, hold - 1)
    assert n.lookup("R1", "2.2.2.2") and not n.ping("R1", "2.2.2.2")[0]  # black hole until the timer expires
    tick(n, 1)
    assert n.lookup("R1", "2.2.2.2") is None
    return n


def test_ospf_dead_timer_and_adjacency_forming():
    n = silent_neighbour(["router ospf 1", "network 0.0.0.0 255.255.255.255 area 0"], 40)
    cfg(n, "R2", "int g0/0;no shutdown")
    states = []
    for t in (0, 3, 2, 2):
        tick(n, t)
        states.append(show(n, "R1", "show ip ospf neighbor").split()[-4].split("/")[0])
    assert states == ["INIT", "EXSTART", "LOADING", "FULL"]
    assert n.lookup("R1", "2.2.2.2")


def test_ospf_dead_time_counts_down():
    n = lan(["router ospf 1", "network 0.0.0.0 255.255.255.255 area 0"])
    cfg(n, "R2", "int g0/0;shutdown")
    tick(n, 25)
    assert "00:00:15" in show(n, "R1", "show ip ospf neighbor")


def test_eigrp_hold_timer():
    n = silent_neighbour(["router eigrp 1", "network 0.0.0.0"], 15, ("S", "int g0/2;shutdown"))
    assert "2.2.2.2" not in show(n, "R1", "show ip route")
    n = lan(["router eigrp 1", "network 0.0.0.0"])
    cfg(n, "R2", "int g0/0;shutdown")  # an administrative shutdown sends a goodbye: no hold time
    assert n.lookup("R1", "2.2.2.2") is None


def test_rip_invalid_timer():
    silent_neighbour(["router rip", "version 2", "network 10.0.0.0", "network 2.0.0.0"], 180)


def test_direct_link_loss_withdraws_at_once():
    n = square(EIGRP)
    cfg(n, "R1", "int g0/0;shutdown")
    assert [h[0] for h in n.lookup("R1", "4.4.4.4").hops] == ["10.0.13.3"]
