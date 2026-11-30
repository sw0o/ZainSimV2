"""Retest pool: fresh items for targeted sessions. Parametric items carry a computed key;
statement items draw one true and three false statements from a per-skill list."""
import random

from dsl import *

trial("R")
rg = random.Random("zainsim-retest-1")


def pick(*a):
    return rg.choice(a)


# ---------------------------------------------------------------- parametric
def uniq(right, wrongs):
    out, seen = [], {str(right)}
    for w in wrongs:
        t = w[0] if isinstance(w, tuple) else w
        if str(t) not in seen:
            seen.add(str(t))
            out.append((str(t), w[1]) if isinstance(w, tuple) else str(t))
    return out[:3]


for i in range(8):
    p = [18, 19, 20, 21, 22, 23, 26, 27][i]
    ip = f"10.{rg.randrange(256)}.{rg.randrange(256)}.{rg.randrange(1, 255)}"
    n = N(f"{ip}/{p}")
    q1("M", "sub.cidr", "67-70", f"What is the network address of the host {ip}/{p}?", str(n.network_address), uniq(n.network_address, [(n.broadcast_address, "network-vs-broadcast"), (N(f"{ip}/{p + 1}").network_address + 2 ** (31 - p), "block-size"), (N(f"{ip}/{p - 2}").network_address, "block-size"), (n.network_address + 2 ** (32 - p), "block-size"), (n.network_address - 2 ** (32 - p), "block-size")]), f"/{p} blocks contain {n.num_addresses} addresses. The block that contains {ip} starts at {n.network_address}.", calc=lambda n=n: n.network_address)
for i in range(6):
    p = [20, 21, 22, 25, 27, 28][i]
    ip = f"172.{rg.randrange(16, 32)}.{rg.randrange(256)}.{rg.randrange(1, 255)}"
    n = N(f"{ip}/{p}")
    q1("H", "sub.cidr", "67-70", f"Which is the last usable address in the subnet of {ip}/{p}?", str(n.broadcast_address - 1), uniq(n.broadcast_address - 1, [(n.broadcast_address, "network-vs-broadcast"), (n.broadcast_address - 1 + 2 ** (32 - p), "block-size"), (n.network_address + 2 ** (31 - p) - 2, "block-size"), n.network_address + 1]), f"The subnet is {n}. Its broadcast address is {n.broadcast_address}, so the last usable address is one below.", calc=lambda n=n: n.broadcast_address - 1)
for i in range(8):
    base = [16, 16, 20, 18, 22, 12, 21, 24][i]
    need = [60, 300, 12, 30, 5, 1000, 50, 6][i]
    b = next(b for b in range(20) if 2 ** b >= need)
    h = 2 ** (32 - base - b) - 2
    blk = {16: "172.25.0.0", 20: "10.32.16.0", 18: "172.16.64.0", 22: "192.168.4.0", 12: "10.16.0.0", 21: "10.5.8.0", 24: "192.168.9.0"}[base]
    q1("H", "sub.flsm", "67-71", f"{blk}/{base} must be split into at least {need} equal subnets, as large as possible. How many usable hosts does each have?", str(h), uniq(h, [(h + 2, "minus-two"), (2 ** (33 - base - b) - 2, "host-bits"), (2 ** (31 - base - b) - 2, "host-bits"), (2 ** b, "host-bits")]), f"{need} subnets need {b} borrowed bits, giving /{base + b} with {h} usable hosts.", calc=lambda b=b, base=base: 2 ** (32 - base - b) - 2)
for i in range(8):
    blk, sizes = [("10.4.0.0/22", [400, 200, 100]), ("192.168.80.0/23", [200, 100, 50]), ("172.31.16.0/21", [800, 400, 200]), ("10.60.0.0/24", [100, 50, 20]), ("192.168.1.0/24", [60, 60, 30]), ("10.9.8.0/22", [500, 100, 60]), ("172.20.0.0/20", [2000, 900, 250]), ("10.77.4.0/23", [120, 60, 28])][i]
    r = vlsm(blk, sizes)
    q1("H", "sub.vlsm", "72-75", f"{blk} is allocated largest first with no gaps to networks of {sizes[0]}, {sizes[1]} and {sizes[2]} hosts. Which block does the {sizes[2]}-host network receive?" if sizes[0] != sizes[1] else f"{blk} is allocated with no gaps to networks of {sizes[0]}, {sizes[1]} and {sizes[2]} hosts, in this order. Which block does the last one receive?", r[2],
       uniq(r[2], [(r[2].split("/")[0] + "/" + str(int(r[2].split("/")[1]) - 1), "block-size"), (str(IP.ip_address(r[2].split("/")[0]) + 2 ** (32 - int(r[2].split("/")[1]))) + "/" + r[2].split("/")[1], "block-size"), (r[1], "block-size")]), f"The blocks are {', '.join(r)}.", calc=lambda r=r: r[2])
for i in range(8):
    o = rg.randrange(1, 200)
    t = rg.randrange(0, 256)
    pre = [(16, "A"), (pick(18, 19), "B"), (pick(21, 22), "C")]
    routes = {}
    for p, v in pre:
        third = (t & (256 - 2 ** (24 - p))) if v != "C" or i % 2 == 0 else ((t + 2 ** (24 - p)) % 256) & (256 - 2 ** (24 - p))
        routes[f"10.{o}.{third if p > 16 else 0}.0/{p}"] = v
    dst = f"10.{o}.{t}.{rg.randrange(1, 255)}"
    best = lambda dst=dst, routes=routes: max([(N(p).prefixlen, v) for p, v in routes.items() if IP.ip_address(dst) in N(p)] + [(0, "D")])[1]
    q1("H", "rt.lpm", "50-52", f"R1's routing table: " + ", ".join(f"{p} via {v}" for p, v in routes.items()) + f", 0.0.0.0/0 via D. Which next hop is used for {dst}?", best(), [(x, "default-first" if x == "D" else "block-size") for x in "ABCD" if x != best()], "Every matching prefix is compared, and the longest one is used.", calc=best)
for i in range(6):
    prs = [pick(4096, 8192, 24576, 28672, 32768) for _ in range(3)] + [32768]
    if i % 2:
        prs = [32768] * 4
    macs = [f"0c{rg.randrange(16, 250):02x}.{rg.randrange(65536):04x}.{rg.randrange(65536):04x}" for _ in range(4)]
    sw = {f"SW{k + 1}": (prs[k], macs[k]) for k in range(4)}
    w = min(sw, key=lambda k: sw[k])
    lm, hi = min(sw, key=lambda k: sw[k][1]), max(sw, key=lambda k: sw[k])
    q1("M", "stp.root_election stp.bridge_id", "112-114", "Which switch becomes the root bridge in VLAN 1? " + ". ".join(f"{k}: priority {v[0]}, MAC {v[1]}" for k, v in sw.items()) + ".", w, [(k, "mac-only" if k == lm else "highest-wins" if k == hi else None) if (k in (lm, hi)) else k for k in sw if k != w], "The lowest priority wins, and the lowest MAC address breaks a tie.", calc=lambda sw=sw: min(sw, key=lambda k: sw[k]))
for i in range(8):
    c = [(4, 4, 19), (19, 4, 4), (4, 19, 19), (19, 19, 100), (4, 4, 100), (100, 4, 19), (19, 4, 100), (4, 100, 100)][i]
    nm = {4: "Gigabit", 19: "FastEthernet", 100: "10 Mbps Ethernet"}
    a, b = c[0] + c[1], c[2]
    r = min(a, b)
    q1("M", "stp.root_cost", "115,128", f"A switch reaches the root by a path of two links, {nm[c[0]]} then {nm[c[1]]}, or directly by a {nm[c[2]]} link. With classic STP costs, what is its root path cost?", str(r), uniq(r, [(max(a, b), "highest-wins"), (c[0], "cumulative-cost"), (c[1], "cumulative-cost"), (a + b, "cumulative-cost"), r + 4]), f"The two-link path costs {a} and the direct path {b}. The lower value is used.", calc=lambda a=a, b=b: min(a, b))
for i in range(6):
    m1, m2 = [("0cf1.0000.0%d00" % (k), "0cf1.0000.0%d00" % (k2)) for k, k2 in ((2, 7), (8, 3), (5, 6), (9, 1), (4, 2), (3, 5))][i]
    fast = i in (1, 4)
    t = stp_t({"SW1": (320, 40, 4096, "0cf1.0000.0000", "g0/1 g0/2"), "SW2": (120, 240, 32768, m1, "g0/1 g0/2"), "SW3": (520, 240, 32768, m2, "g0/1 g0/2")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 SW3 g0/1", "SW2 g0/2 SW3 g0/2"])
    if fast:
        t["devices"]["SW2"]["config"] += ["interface g0/1", "spanning-tree cost 19"]
    nn = net(t)
    alt = next(f"{d} {x.replace('GigabitEthernet', 'G')}" for d in nn.stp for x, p in nn.stp[d][1].ports.items() if p.role == "Altn")
    opts = ["SW2 G0/1", "SW2 G0/2", "SW3 G0/2", "SW3 G0/1"]
    q1("H", "stp.designated stp.root_port", "115-119", f"SW1 is root. SW2 has MAC {m1} and SW3 has MAC {m2}, both with default priority." + (" SW2 G0/1 has `spanning-tree cost 19`." if fast else "") + " All links are Gigabit. Which port is non-designated?", alt, [(x, "bid-before-cost") for x in opts if x != alt], "Find each root port by the lowest root path cost first. On the remaining segment compare root path cost, then Bridge ID.", ex=[topo("VLAN 1 topology", t)], calc=lambda alt=alt: alt)
for i in range(6):
    ref_, bws = [(100, (1000, 100, 10)), (1000, (1000, 100, 100)), (10000, (10000, 1000, 100)), (100000, (10000, 1000, 1000)), (1000, (10, 1000, 100)), (10000, (1000, 1000, 1000))][i]
    cs = [max(1, ref_ // b) for b in bws]
    q1("H", "ospf.cost", "175-177", f"All routers use reference bandwidth {ref_} Mbps. The outgoing interfaces on a path run at {bws[0]}, {bws[1]} and {bws[2]} Mbps. What is the OSPF cost?", str(sum(cs)), uniq(sum(cs), [(sum(cs[:2]), "cumulative-cost"), (max(cs), "cumulative-cost"), (sum(max(1, 100 // b) for b in bws), "ref-bw"), (sum(cs) + 1, "cumulative-cost"), sum(cs) + 10]), f"The interface costs are {cs[0]}, {cs[1]} and {cs[2]}; values below 1 become 1. The total is {sum(cs)}.", calc=lambda bws=bws, ref_=ref_: sum(max(1, ref_ // b) for b in bws))
for i in range(6):
    rs = {f"R{k}": (pick(0, 1, 1, 10) if k < 4 else 1, f"{rg.randrange(1, 9)}.{k}.{k}.{k}") for k in range(1, 5)}
    el = sorted([k for k in rs if rs[k][0] > 0], key=lambda k: (rs[k][0], int(IP.ip_address(rs[k][1]))), reverse=True)
    if len(el) < 2:
        continue
    right = f"{el[0]} and {el[1]}"
    lo = sorted(rs, key=lambda k: int(IP.ip_address(rs[k][1])))
    q1("H", "ospf.dr_bdr", "184-185", "Four routers start OSPF together on one Ethernet segment. Which become DR and BDR? " + ". ".join(f"{k}: priority {p}, router ID {r}" for k, (p, r) in rs.items()) + ".", right, uniq(right, [(f"{lo[0]} and {lo[1]}", "lowest-wins"), (f"{el[1]} and {el[0]}", "lowest-wins"), (f"{lo[-1]} and {lo[-2]}", "highest-wins"), (f"{lo[-1]} and {lo[0]}", "highest-wins"), f"{lo[1]} and {lo[2]}", f"{lo[2]} and {lo[0]}"]), "The highest priority wins, then the highest router ID. Priority 0 is excluded.", calc=lambda el=el: f"{el[0]} and {el[1]}")
for i in range(5):
    g = rg.randrange(10, 250)
    v = 1 + i % 2
    m = f"0000.0c07.ac{g:02x}" if v == 1 else f"0000.0c9f.f{g:03x}"
    q1("M", "fhrp.protocols fhrp.hsrp", "193", f"What is the virtual MAC address of HSRP version {v}, group {g}?", m, uniq(m, [(f"0000.0c9f.f{g:03x}" if v == 1 else f"0000.0c07.ac{g:02x}", "vmac"), (f"0000.5e00.01{g:02x}", "vmac"), (f"0000.0c07.ac{g % 100:02d}" if v == 1 else f"0000.0c9f.f{g:03d}", "vmac"), "0007.b400.0001"]), f"Group {g} is {g:x} in hexadecimal. Version 1 uses 0000.0c07.acXX and version 2 uses 0000.0c9f.fXXX.", calc=lambda m=m: m)
for i in range(5):
    s, l = rg.randrange(1000, 9000), rg.choice([100, 500, 1000, 1460])
    q1("M", "l4.tcp", "199-201", f"A host receives a TCP segment with sequence number {s} and {l} bytes of data, with nothing missing. Which acknowledgment number does it send?", str(s + l), uniq(s + l, [(s + 1, "seq-ack"), (s + l + 1, "seq-ack"), (s, "seq-ack"), (l, "seq-ack")]), f"The next expected byte is {s} + {l} = {s + l}.", calc=lambda s=s, l=l: s + l)
for i in range(5):
    fd = rg.randrange(20, 60) * 100
    a = (fd + rg.randrange(1, 9) * 100, fd - rg.randrange(1, 9) * 100)
    b = (fd + rg.randrange(1, 9) * 100 + 50, fd + rg.randrange(1, 9) * 100)
    q1("H", "dyn.eigrp", "167-168", f"The successor's feasible distance is {fd}. Path A has metric {a[0]} and reported distance {a[1]}. Path B has metric {b[0]} and reported distance {b[1]}. Which path is a feasible successor?", "Path A only", [("Path B only", "fd-rd"), ("Both paths", "fd-rd"), ("Neither path", "fd-rd")], f"The reported distance must be lower than {fd}. Only path A qualifies.", calc=lambda a=a, b=b, fd=fd: "Path A only" if a[1] < fd <= b[1] else "")
AD = {"connected": 0, "static": 1, "external BGP": 20, "internal EIGRP": 90, "OSPF": 110, "IS-IS": 115, "RIP": 120}
for i in range(6):
    ks = rg.sample([k for k in AD if k != "connected"], 4)
    ms = [rg.randrange(1, 50000) for _ in ks]
    w = min(ks, key=AD.get)
    q1("M", "dyn.ad_metric", "154-158", "A router learns the same prefix from four sources with these metrics: " + ", ".join(f"{k} (metric {m})" for k, m in zip(ks, ms)) + ". Which route is installed?", w, [(k, "metric-over-ad") for k in ks if k != w], "The lowest administrative distance wins. Metrics of different sources are not compared.", calc=lambda ks=ks: min(ks, key=AD.get))
MODES = ["trunk", "access", "dynamic auto", "dynamic desirable"]


def dtp(a, b):
    def one(x, y):
        if x in ("trunk", "access"):
            return x
        if y == "access":
            return "access"
        return "trunk" if x == "dynamic desirable" or y in ("trunk", "dynamic desirable") else "access"
    r = (one(a, b), one(b, a))
    return "Trunk on both ends" if r == ("trunk",) * 2 else "Access on both ends" if r == ("access",) * 2 else "Mismatch between the ends"


for a, b in (("dynamic auto", "dynamic auto"), ("dynamic auto", "dynamic desirable"), ("trunk", "dynamic auto"), ("access", "dynamic desirable"), ("trunk", "access"), ("dynamic desirable", "dynamic desirable")):
    r = dtp(a, b)
    q1("M", "vlan.dtp_vtp vlan.trunk", "105-106", f"SW1 is set to `switchport mode {a}` and SW2 to `switchport mode {b}`. DTP is not disabled. What is the result?", r, [(x, "dtp-auto") for x in ("Trunk on both ends", "Access on both ends", "Mismatch between the ends", "Err-disabled on both ends") if x != r], "Trunk and desirable send DTP, auto only answers, and access never negotiates.", calc=lambda a=a, b=b: dtp(a, b))
OK = {frozenset(x) for x in (("active",), ("active", "passive"), ("desirable",), ("desirable", "auto"), ("on",))}
for a, b in (("active", "passive"), ("passive", "passive"), ("desirable", "auto"), ("auto", "active"), ("on", "on"), ("on", "passive"), ("desirable", "active")):
    r = ("LACP EtherChannel" if "active" in (a, b) else "PAgP EtherChannel" if "desirable" in (a, b) else "Static EtherChannel") if frozenset((a, b)) in OK else "No EtherChannel"
    q1("M", "ec.negotiation", "138-140", f"One end uses `channel-group mode {a}` and the other `channel-group mode {b}`. What forms?", r, [(x, "proto-mix" if a != b else "passive-both") for x in ("LACP EtherChannel", "PAgP EtherChannel", "Static EtherChannel", "No EtherChannel") if x != r], "Both ends must use the same protocol and at least one must initiate. `on` works only with `on`.")
for i in range(4):
    ttl, hops = rg.randrange(30, 200), rg.randrange(2, 9)
    q1("M", "ip.packet_life ip.header", "47-49,59-66", f"A packet is sent with TTL {ttl} and crosses {hops} routers. What TTL does the destination see?", str(ttl - hops), uniq(ttl - hops, [ttl, ttl - hops + 1, ttl - hops - 1]), f"Each of the {hops} routers subtracts one.", calc=lambda ttl=ttl, hops=hops: ttl - hops)
for i in range(5):
    lo, ph = f"10.{rg.randrange(1, 99)}.0.1", f"192.168.{rg.randrange(1, 99)}.1"
    lo2 = f"172.16.{rg.randrange(1, 99)}.1"
    man = f"{rg.randrange(1, 9)}.0.0.{rg.randrange(1, 9)}"
    r = man if i % 2 else lo2
    q1("M", "ospf.rid", "166,174,183", f"A router has loopbacks {lo} and {lo2} and a Gigabit interface with {ph}, all up" + (f", and `router-id {man}` is configured before OSPF starts" if i % 2 else ", and no router ID is configured") + ". Which OSPF router ID is used?", r, uniq(r, [(ph, "highest-wins"), (lo, "lowest-wins"), (lo2, "highest-wins"), (man, None) if i % 2 else "0.0.0.0"]), "A manual ID comes first, then the highest loopback address, then the highest physical address.", calc=lambda r=r: r)
for i in range(4):
    bad = ["area 0 and area 1", "hello 10 and hello 5", "10.0.0.1/30 and 10.0.0.2/29", "the same router ID on both"][i]
    q1("M", "ospf.adjacency", "188-189", f"Two OSPF routers on a link differ in process ID and cost, and also have {bad}. What prevents the adjacency?", bad, [("The process IDs", "pid-match"), "The costs", "Nothing, they become FULL"], "Area, timers, subnet and unique router IDs are required. Process ID and cost are local.")
for i in range(4):
    ad = [(110, "OSPF", 111), (90, "internal EIGRP", 95), (120, "RIP", 130), (1, "another static route", 5)][i]
    q1("M", "dyn.floating", "158", f"A prefix is normally reached through {ad[1]}. Which administrative distance makes a static route to the same prefix a floating backup?", str(ad[2]), uniq(ad[2], [(str(ad[0]), "metric-over-ad"), (str(max(0, ad[0] - 1)), "lowest-wins"), ("255", "highest-wins")]), f"It must be higher than {ad[0]} and lower than 255, which means unusable.", calc=lambda ad=ad: ad[2])

# ---------------------------------------------------------------- statements
ST = {
    "fund.devices": ("3", ["A router connects separate networks", "A switch connects hosts in one LAN", "A firewall filters traffic by configured rules", "One device can be client and server at different times"], ["A hub separates broadcast domains", "A Layer 2 switch routes between subnets", "A server is always a special type of hardware", "A firewall is needed for hosts to reach their own switch", "A router forwards frames by MAC table only"]),
    "fund.cabling": ("4-9", ["Single-mode fibre reaches further than multimode", "UTP is limited to about 100 m", "A PC transmits on pins 1 and 2", "1000BASE-T uses four pairs"], ["Fibre is affected by electromagnetic interference", "A crossover cable joins a PC to a switch without Auto MDI-X", "100BASE-T uses eight wires", "Multimode fibre uses one path of light", "Switches transmit on pins 1 and 2"]),
    "fund.osi": ("10-14", ["A segment is the Layer 4 PDU", "Routers operate at Layer 3", "The Data Link layer adds a header and a trailer", "Same-layer interaction is between two hosts"], ["A frame is the Layer 3 PDU", "Ports are Layer 2 addresses", "The Session layer selects routes", "Adjacent-layer interaction is between two hosts", "The Physical layer adds a trailer"]),
    "ios.modes": ("15-16", ["`do` runs an EXEC command from configuration mode", "`enable` enters privileged EXEC mode", "`end` leaves configuration mode completely"], ["`exit` in interface mode closes the session", "Global configuration is entered from user EXEC", "The > prompt means privileged EXEC", "`disable` removes the configuration", "TAB executes the command"]),
    "ios.config_mgmt": ("17", ["The startup-config is stored in NVRAM", "Changes take effect in the running-config at once", "`write memory` saves the running-config"], ["The running-config survives a power loss", "`show startup-config` saves the configuration", "The startup-config changes with every command", "`reload` saves the configuration first", "The running-config is stored in NVRAM"]),
    "ios.passwords": ("16-18", ["`enable secret` overrides `enable password`", "Type 7 encryption is weak", "`no service password-encryption` does not decrypt existing passwords"], ["`enable secret` is stored in clear text", "`service password-encryption` creates MD5 hashes", "Both enable passwords are accepted", "The enable password is checked first", "Type 5 is easier to reverse than type 7"]),
    "ios.interfaces": ("39-46", ["Router interfaces are shut down by default", "CRC errors mean that the frame check failed", "A duplex mismatch causes collisions", "Runts are frames below 64 bytes"], ["Switch ports are administratively down by default", "A speed mismatch leaves the link up with errors", "Giants are frames below 64 bytes", "down/down means the shutdown command is applied", "Half duplex sends and receives at the same time"]),
    "eth.frame": ("21-24,26", ["The FCS is 4 bytes", "The Type field can identify IPv4", "A MAC address has 48 bits", "The SFD marks the end of the preamble"], ["The FCS is in the header", "The preamble is 14 bytes", "The OUI is the last three bytes", "The source MAC comes before the destination MAC", "A MAC address has 32 bits"]),
    "eth.mac_learning": ("24-25,28-29", ["Switches learn from source MAC addresses", "Unknown unicast frames are flooded", "Dynamic entries age out after 5 minutes"], ["Switches learn from destination MAC addresses", "Broadcast frames are dropped by switches", "Known unicast frames are flooded", "Switches rewrite the source MAC address", "A frame is sent back out of its incoming port when unknown"]),
    "eth.arp": ("27-28", ["An ARP request is broadcast", "An ARP reply is normally unicast", "Hosts use ARP for their gateway when the destination is remote"], ["ARP resolves MAC addresses to names", "Routers forward ARP broadcasts", "ARP requests are sent to the DR", "The ARP table maps MAC addresses to ports", "A host uses ARP for remote hosts directly"]),
    "ip.addressing": ("30-38", ["127.0.0.0/8 is for loopback", "All host bits 1 is the broadcast address", "Class D is for multicast", "192.0.0.0 begins class C"], ["All host bits 0 is the broadcast address", "Class B starts at 192", "The broadcast address can be assigned to a host", "An IPv4 address has 48 bits", "Class E is for private hosts"]),
    "ip.header": ("47-49", ["The IHL counts in 4-byte units", "Protocol 6 is TCP", "The DF bit forbids fragmentation", "The checksum covers the header only"], ["Protocol 17 is TCP", "TTL is increased at each router", "The minimum header is 40 bytes", "The header contains port numbers", "The Identification field is the sequence number"]),
    "ip.packet_life": ("59-66", ["Each router builds a new Ethernet header", "IP addresses stay the same end to end", "A host sends remote packets to its gateway's MAC address"], ["The destination MAC is the server's on every link", "Routers replace the source IP address", "Switches decrement the TTL", "The TTL stays the same across routers", "The FCS is kept from the first link"]),
    "rt.fundamentals": ("50-52", ["A local route is a /32", "Connected routes appear when an interface is up with an address", "Packets without a match are dropped"], ["A local route covers the whole subnet", "Connected routes need a routing protocol", "Packets without a match are flooded", "The first matching route in the list is used", "Local routes have distance 110"]),
    "rt.static": ("53-57", ["A static route can name a next hop, an exit interface or both", "Two-way reachability needs routes in both directions", "A static route is removed when its next hop cannot be resolved"], ["A static route adapts to remote failures", "Static routes use wildcard masks", "Static routes have distance 110", "A static route needs a process ID", "Static routes are advertised automatically"]),
    "rt.default": ("58", ["The default route is 0.0.0.0/0", "The default route is the least specific route", "It sets the gateway of last resort"], ["The default route is preferred over a /24", "The default route has a /32 mask", "A router can have a default route only with OSPF", "The default route matches only private addresses", "It is installed by default on every router"]),
    "vlan.access": ("76-83", ["VLANs separate broadcast domains", "VLAN 1 exists by default", "An access port belongs to one VLAN"], ["Access ports send tagged frames", "VLAN 1 can be deleted", "A switch routes between VLANs at Layer 2", "Each VLAN needs its own switch", "VLAN names must match the subnet"]),
    "vlan.trunk": ("84-92", ["802.1Q adds a 4-byte tag", "`allowed vlan add` keeps the existing list", "A VLAN must exist on a switch to be forwarded by it"], ["`allowed vlan 10` adds VLAN 10 to the list", "The VID field has 16 bits", "ISL is the IEEE standard", "Trunks carry one VLAN", "VLAN 4095 is usable"]),
    "vlan.native": ("87,91,97", ["Native VLAN frames are untagged", "The native VLAN is 1 by default", "The native VLAN should match on both ends"], ["Native VLAN frames carry tag 1", "Each trunk has several native VLANs", "The native VLAN is always allowed", "An access port's VLAN is its native VLAN tag", "Routers cannot use a native VLAN"]),
    "ivr.roas": ("93-97", ["Each sub-interface has its own `encapsulation dot1q`", "The physical interface must be up", "The switch port to the router is a trunk"], ["The sub-interface number must equal the VLAN", "Each VLAN needs a physical router port", "The switch port is an access port", "`ip routing` must be entered on the router", "Hosts use the switch's address as gateway"]),
    "ivr.svi": ("98-104", ["`ip routing` enables routing between SVIs", "`no switchport` creates a routed port", "An SVI needs an active port in its VLAN"], ["An SVI needs a trunk to a router", "SVIs use `encapsulation dot1q`", "An SVI is up even when its VLAN is missing", "Routed ports belong to VLAN 1", "SVIs are only for Layer 2 switches"]),
    "stp.states": ("120", ["Learning ports build the MAC table", "Blocking ports receive BPDUs", "Listening is transitional"], ["Blocking ports forward user frames", "Listening ports learn MAC addresses", "Forwarding ports ignore BPDUs", "Learning is a stable state", "Classic STP has three states"]),
    "stp.timers": ("121-122", ["The default hello time is 2 seconds", "Max age is 20 seconds by default", "The root bridge's timers are used"], ["Forward delay is 30 seconds by default", "Each switch uses its own timers", "BPDUs are sent every 10 seconds", "Max age is 15 seconds by default", "Root ports originate BPDUs in classic STP"]),
    "stp.toolkit": ("122-123", ["PortFast skips listening and learning", "BPDU Guard err-disables the port", "PortFast is for end-host ports"], ["PortFast disables STP", "BPDU Guard blocks user frames only", "PortFast is for trunks between switches", "BPDU Guard elects the root", "An err-disabled port recovers alone by default"]),
    "stp.rstp": ("127-134", ["RSTP has three port states", "An alternate port backs up the root port", "All switches originate BPDUs"], ["RSTP has five port states", "A backup port backs up the root port", "Only the root originates BPDUs", "RSTP ignores the Bridge ID", "Edge ports wait for the forward delay"]),
    "stp.config": ("123-126", ["Priority is set in steps of 4096", "`root primary` uses 24576 when that is low enough", "Port cost can be set per VLAN"], ["Priority can be any number", "`root secondary` uses 4096", "Port priority is compared before root cost", "`root primary` sets priority 1", "Changes in VLAN 1 apply to all VLANs"]),
    "stp.redundancy": ("109-112", ["Broadcast storms are caused by Layer 2 loops", "MAC flapping occurs in a loop", "Ethernet frames have no TTL"], ["Layer 2 loops stop when the TTL reaches zero", "Redundant links need no protection", "Routers flood broadcasts in a loop", "STP removes redundant cables physically", "Storms occur only with VLANs"]),
    "ec.consistency": ("141-144", ["Members must have the same speed", "Flag s means suspended", "Flag P means bundled"], ["Members must have the same description", "Flag D means designated", "Channel-group numbers must match on both switches", "Flag R means rejected", "Native VLANs of members may differ"]),
    "ec.loadbalance": ("136-137", ["Balancing is per flow", "STP sees one logical interface", "The method is configurable globally"], ["Each frame is split over members", "STP blocks the member links", "One flow uses all members", "Only two links may be bundled", "Balancing is by VLAN number only"]),
    "ec.l3": ("145-148", ["The IP address is on the port-channel", "Member ports use `no switchport`", "Flag RU means Layer 3 in use"], ["The IP address is on each member", "Members must be trunks", "Flag SU means Layer 3", "It needs a VLAN", "Only PAgP supports Layer 3"]),
    "dyn.principles": ("149-153", ["BGP is a path vector protocol", "IGPs work within an autonomous system", "Link-state routers share a map"], ["OSPF is distance vector", "EIGRP is an EGP", "Distance vector routers know the whole topology", "BGP is an IGP", "Dynamic routes never change"]),
    "dyn.rip": ("160-163", ["RIPv2 supports VLSM", "The maximum is 15 hops", "Its distance is 120"], ["RIPv1 advertises masks", "RIP uses bandwidth", "RIP uses 224.0.0.10", "RIP needs an AS number", "RIP updates every 5 seconds"]),
    "ospf.areas_lsa": ("169-171,189", ["All areas connect to area 0", "The DR originates Type 2 LSAs", "An ABR has interfaces in several areas"], ["Area 1 is the backbone", "Type 1 LSAs come only from the DR", "LSAs are flooded every 10 seconds", "Every router has every area's LSDB", "An ASBR joins two areas"]),
    "ospf.config": ("172-174,181", ["The network command uses a wildcard mask", "Passive interfaces are still advertised", "The process ID is local"], ["The process ID must match", "The network command uses a subnet mask only", "Passive interfaces are not advertised", "OSPF has no interface command", "The area can be omitted in the network command"]),
    "ospf.neighbor_states": ("177-180", ["2-Way means both routers saw their own ID", "ExStart elects master and slave", "Full means equal databases"], ["Init means the databases are equal", "Exchange sends complete LSAs", "Loading elects the DR", "DROthers become Full with each other", "Down means hellos are received"]),
    "ospf.network_types": ("183-188", ["Ethernet defaults to broadcast", "Point-to-point has no DR", "The DCE side sets the clock rate"], ["Serial HDLC links elect a DR", "Loopbacks need a cable", "Ethernet defaults to point-to-point", "The DTE side sets the clock rate", "PPP works with HDLC on the other end"]),
    "fhrp.concepts": ("190-192", ["Hosts use the virtual IP as gateway", "FHRPs are non-preemptive by default", "The new active router sends a gratuitous ARP"], ["Hosts change their gateway after a failure", "The virtual MAC changes after a failure", "FHRPs prevent Layer 2 loops", "Both routers always forward in HSRP", "Preemption is on by default in HSRP"]),
    "l4.udp": ("202-203", ["UDP has no sequence numbers", "UDP has a checksum", "Voice normally uses UDP"], ["UDP uses a handshake", "UDP retransmits lost data", "UDP has a window", "File transfer with FTP uses UDP", "UDP guarantees order"]),
    "l4.ports": ("197-198,203-204", ["HTTP uses port 80", "SSH uses port 22", "Telnet uses port 23", "TFTP uses port 69"], ["HTTPS uses port 80", "SSH uses port 23", "FTP control uses port 69", "Ephemeral ports start at 1024", "Well-known ports end at 1024"]),
}
for sk, (pg, true, false) in ST.items():
    for k, t in enumerate(true):
        f = [false[(k * 2 + j) % len(false)] for j in range(3)]
        q1("M" if k else "E", sk, pg, f"Which statement about {S[sk][0]} is correct?", t, f, f"Correct: {t}. The other statements contradict the cited pages.")
