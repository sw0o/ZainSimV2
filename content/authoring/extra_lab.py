"""Extra pool, practical tasks. Each template builds several networks with different
addresses, VLANs, names and faults. Append only: ids follow the order of creation."""
import random

from dsl import *
import dsl

trial("X")
PING = r"100 percent|84 bytes"
rg = random.Random("zainsim-extra-lab-1")
NAMES = ["ENGINEERING", "SALES", "FINANCE", "DESIGN", "SUPPORT", "RESEARCH", "LEGAL", "STUDIO", "CLINIC", "WAREHOUSE", "KITCHEN", "LIBRARY"]
SITES = ["the Basra office", "a hotel", "a hospital wing", "a school", "a data room", "a retail branch", "a clinic", "a factory floor", "a newsroom", "a university lab"]


def fam(name):
    dsl.FAMILY = name


def vl(n):
    return sorted(rg.sample(range(11, 900), n))


def oct2(n=1):
    xs = rg.sample(range(1, 250), n)
    return xs[0] if n == 1 else xs


M24, M30 = "255.255.255.0", "255.255.255.252"
# ================================================================== configuration
fam("cfg-access")
for k in range(3):
    a, b = vl(2)
    na, nb = rg.sample(NAMES, 2)
    x, y = oct2(2)
    cut = [(1, a), (2, b), (3, a), (4, b)] if k % 2 == 0 else [(1, a), (2, a), (3, a), (4, b)]
    pa = [i for i, v in cut if v == a]
    t = T({"SW1": SW(320, 120, "g0/1 g0/2 g0/3 g0/4")} | {f"PC{i}": PC(80 + 120 * i, 300, f"10.{x if v == a else y}.0.{i}/24", f"10.{x if v == a else y}.0.254") for i, v in cut}, [f"SW1 g0/{i} PC{i} e0" for i in (1, 2, 3, 4)])
    lst = lambda v: " and ".join(f"G0/{i}" for i, w in cut if w == v)
    config("M", "vlan.access", "81-83", f"SW1 serves {rg.choice(SITES)}. Separate the two departments.", t,
           [f"Create VLAN {a} named {na} and VLAN {b} named {nb}.", f"{lst(a)} are access ports in VLAN {a}.", f"{lst(b)} {'are access ports' if len(pa) == 2 else 'is an access port'} in VLAN {b}."],
           [C("a", f"VLAN {a} is named {na}", "vlan", device="SW1", vid=a, name=na), C("b", f"VLAN {b} is named {nb}", "vlan", device="SW1", vid=b, name=nb)]
           + [C(f"p{i}", f"G0/{i} is an access port in VLAN {v}", "iface", device="SW1", iface=f"g0/{i}", expect={"mode": "access", "access_vlan": v}) for i, v in cut]
           + [C("k", f"PC{pa[0]} still reaches PC{pa[1]}", "ping", preserve=True, **{"from": f"PC{pa[0]}", "to": f"10.{x}.0.{pa[1]}"})],
           ref(SW1=f"vlan {a};name {na};vlan {b};name {nb};" + ";".join(f"int g0/{i};switchport mode access;switchport access vlan {v}" for i, v in cut)),
           "Create and name both VLANs, then make every host port a static access port in its VLAN.")

fam("cfg-basics")
for k in range(4):
    hn = ["EDGE1", "BAGHDAD-R1", "CORE7", "BRANCH-GW"][k]
    sec, o = ["Cisco!23", "Zs-4411", "n3tw0rk", "Trunk8"][k], oct2()
    t = T({"R1": R(200, 120, "g0/0 g0/1"), "SW1": SW(420, 120, "g0/1 g0/2"), "PC1": PC(420, 280, f"192.168.{o}.10/24", f"192.168.{o}.1")}, ["R1 g0/0 SW1 g0/1", "SW1 g0/2 PC1 e0"])
    config("M", "ios.config_mgmt ios.passwords ios.modes ios.interfaces", "15-18,39-40", f"R1 is new. Give it a basic configuration for {rg.choice(SITES)}.", t,
           [f"The hostname is {hn}.", f"The enable secret is {sec}, and clear-text passwords are encrypted by the service.", f"G0/0 is 192.168.{o}.1/24, enabled, with the description LAN.", "The configuration survives a reload."],
           [C("h", f"Hostname is {hn}", "device", device="R1", expect={"hostname": hn}), C("s", "The enable secret is set correctly", "config", 2, device="R1", regex=r"^enable secret"), C("e", "Password encryption service is on", "device", device="R1", expect={"pw_encrypt": True}),
            C("i", f"G0/0 is up with 192.168.{o}.1/24", "iface", 2, device="R1", iface="g0/0", expect={"up": True, "ip": f"192.168.{o}.1/24", "description": "LAN"}), C("p", "PC1 reaches its gateway", "ping", **{"from": "PC1", "to": f"192.168.{o}.1"}), C("w", "The configuration is saved after the last change", "saved", 2, device="R1", regex=rf"^hostname {hn}")],
           [["R1", [f"hostname {hn}", f"enable secret {sec}", "service password-encryption", "interface g0/0", "description LAN", f"ip address 192.168.{o}.1 {M24}", "no shutdown", "end", "copy running-config startup-config"]]],
           "Router interfaces start shut down. The running-config is lost at a reload unless it is copied to the startup-config, and it must be saved after the last change.",
           alt=[[["R1", ["int g0/0", f"ip add 192.168.{o}.1 {M24}", "desc LAN", "no shut", "exit", "service password-encryption", f"enable secret {sec}", f"hostname {hn}", "end", "write"]]]])

fam("cfg-ports")
for k in range(3):
    v, w = vl(2)
    d = rg.choice(["UPLINK", "PRINTER", "CAMERA"])
    t = T({"SW1": SW(200, 120, "g0/1 g0/2 g0/3 g0/4 g1/0"), "SW2": SW(440, 120, "g0/1 g0/2"), "PC1": PC(200, 280, f"10.{v % 200}.0.1/24", f"10.{v % 200}.0.254"), "PC2": PC(440, 280, f"10.{v % 200}.0.2/24", f"10.{v % 200}.0.254")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 PC1 e0", "SW2 g0/2 PC2 e0"])
    sp = ["100", "1000", "100"][k]
    config("M", "ios.interfaces vlan.access", "41-46,81-83", f"Prepare the ports of SW1 and its link to SW2 in {rg.choice(SITES)}.", t,
           [f"G0/1 on both switches uses speed {sp} and full duplex, set manually.", f"SW1 G0/1 has the description {d}.", f"The unused ports G0/3, G0/4 and G1/0 of SW1 are access ports in VLAN {w} named UNUSED and shut down.", "PC1 can still ping PC2."],
           [C(f"{s}s", f"{s} G0/1 speed {sp}, full duplex", "iface", device=s, iface="g0/1", expect={"speed": sp, "duplex": "full"}) for s in ("SW1", "SW2")] + [C("d", "Description of SW1 G0/1", "iface", device="SW1", iface="g0/1", expect={"description": d}), C("n", f"VLAN {w} is named UNUSED", "vlan", device="SW1", vid=w, name="UNUSED")]
           + [C(f"u{i}", f"{p.upper()} is parked and shut down", "iface", device="SW1", iface=p, expect={"mode": "access", "access_vlan": w, "admin_up": False}) for i, p in enumerate(("g0/3", "g0/4", "g1/0"))] + [C("k", "PC1 reaches PC2", "ping", preserve=True, **{"from": "PC1", "to": f"10.{v % 200}.0.2"})],
           ref(SW1=f"int g0/1;speed {sp};duplex full;description {d};vlan {w};name UNUSED;int range g0/3 - 4 , g1/0;switchport mode access;switchport access vlan {w};shutdown", SW2=f"int g0/1;speed {sp};duplex full"), "Speed must match on both ends or the link goes down, and duplex must match to avoid collisions. Unused ports are parked and shut down.")

fam("cfg-static")
for k in range(4):
    a, b, c = oct2(3)
    n = 10 + k
    t = T({"R1": R(120, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 172.16.{a}.1 {M24};no shut"), "R2": R(320, 120, "g0/0 g0/1 g0/2", f"int g0/0;ip address 10.{n}.0.2 {M30};no shut;int g0/1;ip address 10.{n}.0.5 {M30};no shut;int g0/2;ip address 172.16.{c}.1 {M24};no shut"), "R3": R(520, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.6 {M30};no shut;int g0/1;ip address 172.16.{b}.1 {M24};no shut"),
           "PC1": PC(120, 280, f"172.16.{a}.10/24", f"172.16.{a}.1"), "PC2": PC(320, 280, f"172.16.{c}.10/24", f"172.16.{c}.1"), "PC3": PC(520, 280, f"172.16.{b}.10/24", f"172.16.{b}.1")}, ["R1 g0/0 R2 g0/0", "R2 g0/1 R3 g0/0", "R1 g0/1 PC1 e0", "R2 g0/2 PC2 e0", "R3 g0/1 PC3 e0"])
    dflt = k % 2 == 0
    r1 = f"ip route 0.0.0.0 0.0.0.0 10.{n}.0.2" if dflt else f"ip route 172.16.{b}.0 {M24} 10.{n}.0.2;ip route 172.16.{c}.0 {M24} 10.{n}.0.2"
    r3 = f"ip route 0.0.0.0 0.0.0.0 10.{n}.0.5" if dflt else f"ip route 172.16.{a}.0 {M24} 10.{n}.0.5;ip route 172.16.{c}.0 {M24} 10.{n}.0.5"
    ck = [C("d1", "R1 has a default route through R2", "route", device="R1", prefix="0.0.0.0/0", code="S", nh=f"10.{n}.0.2"), C("d3", "R3 has a default route through R2", "route", device="R3", prefix="0.0.0.0/0", code="S", nh=f"10.{n}.0.5")] if dflt else \
         [C("d1", f"R1 has a specific route to 172.16.{b}.0/24", "route", device="R1", prefix=f"172.16.{b}.0/24", code="S", nh=f"10.{n}.0.2"), C("d3", f"R3 has a specific route to 172.16.{a}.0/24", "route", device="R3", prefix=f"172.16.{a}.0/24", code="S", nh=f"10.{n}.0.5")]
    config("M" if dflt else "H", "rt.static rt.default rt.fundamentals" if dflt else "rt.static rt.fundamentals", "50-58", "Three sites must reach each other with static routing only. " + ("Use as few routes as possible on the edge routers." if dflt else "Security forbids default routes on every router."), t,
           [("R1 and R3 each use one default route." if dflt else "R1 and R3 use one /24 route for each remote LAN."), "R2 has one /24 static route for each remote LAN.", "Every PC can ping every other PC."],
           ck + [C("r1", f"R2 routes 172.16.{a}.0/24 to R1", "route", device="R2", prefix=f"172.16.{a}.0/24", code="S", nh=f"10.{n}.0.1"), C("r3", f"R2 routes 172.16.{b}.0/24 to R3", "route", device="R2", prefix=f"172.16.{b}.0/24", code="S", nh=f"10.{n}.0.6"), C("p", "PC1 reaches PC3", "ping", 2, **{"from": "PC1", "to": f"172.16.{b}.10"}), C("q", "PC2 reaches PC1", "ping", **{"from": "PC2", "to": f"172.16.{a}.10"})],
           ref(R1=r1, R2=f"ip route 172.16.{a}.0 {M24} 10.{n}.0.1;ip route 172.16.{b}.0 {M24} 10.{n}.0.6", R3=r3), "Both directions need a route. The middle router always needs a specific route to each LAN that is not connected to it.")

fam("cfg-floating")
for k in range(3):
    a, b, d = oct2(2) + [rg.randrange(20, 200)]
    n = 60 + k
    t = T({"R1": R(120, 120, "g0/0 g0/1 g0/2", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 10.{n}.0.5 {M30};no shut;int g0/2;ip address 192.168.{a}.1 {M24};no shut"), "R2": R(460, 120, "g0/0 g0/1 g0/2", f"int g0/0;ip address 10.{n}.0.2 {M30};no shut;int g0/1;ip address 10.{n}.0.6 {M30};no shut;int g0/2;ip address 192.168.{b}.1 {M24};no shut"), "PC1": PC(120, 280, f"192.168.{a}.10/24", f"192.168.{a}.1"), "PC2": PC(460, 280, f"192.168.{b}.10/24", f"192.168.{b}.1")}, ["R1 g0/0 R2 g0/0", "R1 g0/1 R2 g0/1", "R1 g0/2 PC1 e0", "R2 g0/2 PC2 e0"])
    config("H", "dyn.floating rt.static dyn.ad_metric", "53-57,154-158", f"R1 and R2 are joined by two links. G0/0 is the main link and G0/1 is the backup, in both directions.", t,
           ["Each router has a static route to the other's LAN over G0/0 with the default distance.", f"Each router has a floating static route over G0/1 with administrative distance {d}.", "PC1 and PC2 reach each other normally, and also when the main link fails."],
           [C("a", "R1 primary route", "route", device="R1", prefix=f"192.168.{b}.0/24", code="S", nh=f"10.{n}.0.2", ad=1), C("b", "R2 primary route", "route", device="R2", prefix=f"192.168.{a}.0/24", code="S", nh=f"10.{n}.0.1", ad=1), C("c", f"R1 backup with distance {d}", "route_after_fail", 2, device="R1", prefix=f"192.168.{b}.0/24", nh=f"10.{n}.0.6", ad=d, fail=[["R1", "g0/0"]]), C("e", f"R2 backup with distance {d}", "route_after_fail", 2, device="R2", prefix=f"192.168.{a}.0/24", nh=f"10.{n}.0.5", ad=d, fail=[["R1", "g0/0"]]), C("p", "PC1 reaches PC2", "ping", **{"from": "PC1", "to": f"192.168.{b}.10"}), C("f", "PC1 reaches PC2 when the main link fails", "ping", 2, fail=[["R1", "g0/0"]], **{"from": "PC1", "to": f"192.168.{b}.10"})],
           ref(R1=f"ip route 192.168.{b}.0 {M24} 10.{n}.0.2;ip route 192.168.{b}.0 {M24} 10.{n}.0.6 {d}", R2=f"ip route 192.168.{a}.0 {M24} 10.{n}.0.1;ip route 192.168.{a}.0 {M24} 10.{n}.0.5 {d}"), "A higher administrative distance keeps the backup out of the table until the primary route is removed. Both directions need a backup.")

fam("cfg-trunk")
for k in range(4):
    a, b, nat, no_ = rg.sample(range(11, 900), 4)
    al = ",".join(str(x) for x in sorted((a, b, nat)))
    vs = ",".join(str(x) for x in sorted((a, b, nat, no_)))
    cfg = f"int g0/2;switchport mode access;switchport access vlan {a};int g0/3;switchport mode access;switchport access vlan {b}"
    x, y = oct2(2)
    t = T({"SW1": SW(200, 120, "g0/1 g0/2 g0/3", f"vlan {vs}", cfg), "SW2": SW(460, 120, "g0/1 g0/2 g0/3", f"vlan {vs}", cfg, "int g0/1;switchport mode access"), "PC1": PC(120, 280, f"10.1.{x}.1/24", f"10.1.{x}.254"), "PC2": PC(260, 280, f"10.1.{y}.1/24", f"10.1.{y}.254"), "PC3": PC(400, 280, f"10.1.{x}.2/24", f"10.1.{x}.254"), "PC4": PC(540, 280, f"10.1.{y}.2/24", f"10.1.{y}.254")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 PC1 e0", "SW1 g0/3 PC2 e0", "SW2 g0/2 PC3 e0", "SW2 g0/3 PC4 e0"])
    rr = f"int g0/1;switchport mode trunk;switchport nonegotiate;switchport trunk native vlan {nat};switchport trunk allowed vlan {al}"
    config("H", "vlan.trunk vlan.native vlan.dtp_vtp", "86-92,105-106", f"Two switches in {rg.choice(SITES)} need a hardened trunk on G0/1.", t,
           ["Both ends are manual trunks with DTP negotiation disabled.", f"The native VLAN is {nat}.", f"Only VLANs {a}, {b} and {nat} are allowed. VLAN {no_} must not cross.", "Hosts in the same VLAN reach each other."],
           [C(f"{s}m", f"{s} G0/1 is a manual trunk without negotiation", "iface", device=s, iface="g0/1", expect={"mode": "trunk", "nonegotiate": True}) for s in ("SW1", "SW2")] + [C(f"{s}n", f"{s} G0/1 native VLAN and allowed list", "iface", device=s, iface="g0/1", expect={"native": nat, "allowed": al}) for s in ("SW1", "SW2")] + [C("p", "PC1 reaches PC3", "ping", **{"from": "PC1", "to": f"10.1.{x}.2"}), C("q", "PC2 reaches PC4", "ping", **{"from": "PC2", "to": f"10.1.{y}.2"})],
           ref(SW1=rr, SW2=rr), "Both ends need the same native VLAN and the same allowed list. `switchport nonegotiate` stops DTP on a manual trunk.")

fam("cfg-roas")
for k in range(3):
    a, b = vl(2)
    x, y = oct2(2)
    pl = [25, 26, 24][k]
    nx, ny = list(N(f"172.20.{x}.0/24").subnets(new_prefix=pl))[0], list(N(f"172.20.{y}.0/24").subnets(new_prefix=pl))[-1]
    gx, gy = str(nx.broadcast_address - 1), str(ny.broadcast_address - 1)
    hx, hy = str(nx.network_address + 5), str(ny.network_address + 5)
    t = T({"R1": R(320, 40, "g0/0"), "SW1": SW(320, 160, "g0/1 g0/2 g0/3", f"vlan {a},{b}", f"int g0/2;switchport mode access;switchport access vlan {a};int g0/3;switchport mode access;switchport access vlan {b}"), "PC1": PC(200, 300, f"{hx}/{pl}", gx), "PC2": PC(440, 300, f"{hy}/{pl}", gy)}, ["R1 g0/0 SW1 g0/1", "SW1 g0/2 PC1 e0", "SW1 g0/3 PC2 e0"])
    config("H", "ivr.roas vlan.trunk sub.cidr", "67-70,93-97", "Route between two VLANs with router-on-a-stick. The switch access ports are ready.", t,
           ["SW1 G0/1 is a trunk.", f"R1 uses sub-interfaces G0/0.{a} and G0/0.{b} for VLANs {a} and {b}.", f"Each gateway is the last usable address of its PC's subnet: PC1 is {hx}/{pl} and PC2 is {hy}/{pl}.", "PC1 and PC2 can ping each other."],
           [C("t", "SW1 G0/1 operates as a trunk", "iface", device="SW1", iface="g0/1", expect={"oper_mode": "trunk"}), C("a", f"G0/0.{a} is up with {gx}/{pl}", "iface", 2, device="R1", iface=f"g0/0.{a}", expect={"up": True, "dot1q": a, "ip": f"{gx}/{pl}"}), C("b", f"G0/0.{b} is up with {gy}/{pl}", "iface", 2, device="R1", iface=f"g0/0.{b}", expect={"up": True, "dot1q": b, "ip": f"{gy}/{pl}"}), C("p", "PC1 reaches PC2", "ping", 2, **{"from": "PC1", "to": hy})],
           ref(R1=f"int g0/0;no shutdown;int g0/0.{a};encapsulation dot1q {a};ip address {gx} {nx.netmask};int g0/0.{b};encapsulation dot1q {b};ip address {gy} {ny.netmask}", SW1="int g0/1;switchport mode trunk"), f"The gateways are the last usable addresses, {gx} and {gy}. Each sub-interface names its VLAN, and the physical interface must be enabled.")

fam("cfg-svi")
for k in range(3):
    a, b = vl(2)
    x = oct2()
    t = T({"R1": R(320, -20, "g0/0", f"int g0/0;ip address 10.254.{x}.1 {M30};no shut;int lo0;ip address 198.18.0.{k + 1} 255.255.255.255;ip route 10.{x}.0.0 255.255.0.0 10.254.{x}.2"), "DSW": SW(320, 120, "g0/1 g0/2 g0/3", f"vlan {a},{b}", f"int g0/2;switchport mode access;switchport access vlan {a};int g0/3;switchport mode access;switchport access vlan {b}", l3=True), "PC1": PC(220, 280, f"10.{x}.1.10/24", f"10.{x}.1.1"), "PC2": PC(420, 280, f"10.{x}.2.10/24", f"10.{x}.2.1")}, ["R1 g0/0 DSW g0/1", "DSW g0/2 PC1 e0", "DSW g0/3 PC2 e0"])
    config("H", "ivr.svi rt.default", "58,98-104", f"DSW replaces a router-on-a-stick in {rg.choice(SITES)}. R1 is complete.", t,
           [f"SVIs: VLAN {a} = 10.{x}.1.1/24 and VLAN {b} = 10.{x}.2.1/24.", f"G0/1 is a routed port with 10.254.{x}.2/30.", "DSW has a default route to R1.", f"PC1 can ping PC2 and 198.18.0.{k + 1}."],
           [C("s1", f"SVI {a} is up", "iface", device="DSW", iface=f"vlan{a}", expect={"up": True, "ip": f"10.{x}.1.1/24"}), C("s2", f"SVI {b} is up", "iface", device="DSW", iface=f"vlan{b}", expect={"up": True, "ip": f"10.{x}.2.1/24"}), C("rp", "G0/1 is a routed port", "iface", device="DSW", iface="g0/1", expect={"switchport": False, "ip": f"10.254.{x}.2/30", "up": True}), C("d", "Default route through R1", "route", device="DSW", prefix="0.0.0.0/0", code="S", nh=f"10.254.{x}.1"), C("p", "PC1 reaches PC2", "ping", 2, **{"from": "PC1", "to": f"10.{x}.2.10"}), C("i", "PC2 reaches the loopback of R1", "ping", 2, **{"from": "PC2", "to": f"198.18.0.{k + 1}"})],
           ref(DSW=f"ip routing;int vlan {a};ip address 10.{x}.1.1 {M24};no shutdown;int vlan {b};ip address 10.{x}.2.1 {M24};no shutdown;int g0/1;no switchport;ip address 10.254.{x}.2 {M30};ip route 0.0.0.0 0.0.0.0 10.254.{x}.1"), "`ip routing` lets the switch route between SVIs, and `no switchport` turns G0/1 into a routed port.")

fam("cfg-ec2")
for k in range(4):
    g, v, x = rg.randrange(2, 40), vl(1)[0], oct2()
    pr, m1, m2, nm = [("pagp", "desirable", "auto", "PAgP"), ("lacp", "active", "passive", "LACP"), ("on", "on", "on", "a static bundle without negotiation"), ("lacp", "passive", "active", "LACP")][k]
    n = 3 if k % 2 else 2
    lk = [f"SW1 g0/{i} SW2 g0/{i}" for i in range(1, n + 1)]
    ac = f"vlan {v};int g0/4;switchport mode access;switchport access vlan {v}"
    t = T({"SW1": SW(180, 120, "g0/1 g0/2 g0/3 g0/4", ac), "SW2": SW(460, 120, "g0/1 g0/2 g0/3 g0/4", ac), "PC1": PC(180, 280, f"10.{x}.5.1/24", f"10.{x}.5.254"), "PC2": PC(460, 280, f"10.{x}.5.2/24", f"10.{x}.5.254")}, lk + ["SW1 g0/4 PC1 e0", "SW2 g0/4 PC2 e0"])
    config("H", "ec.negotiation ec.consistency ec.loadbalance", "136-144", f"Bundle the {n} links between SW1 and SW2 with {nm}.", t,
           [f"Port-channel {g} on both switches contains G0/1 to G0/{n}.", f"The port-channel is a trunk that allows only VLAN {v}.", "PC1 can ping PC2, also when one link fails."],
           [C(f"{s}e", f"{s}: {n} links bundled as required", "etherchannel", 2, group=g, device=s, members=n, proto=pr, layer=2) for s in ("SW1", "SW2")] + [C(f"{s}t", f"{s}: Po{g} is a trunk for VLAN {v}", "iface", device=s, iface=f"po{g}", expect={"mode": "trunk", "allowed": str(v)}) for s in ("SW1", "SW2")] + [C("f", "PC1 reaches PC2 with one link down", "ping", 2, fail=[["SW1", "g0/1"]], **{"from": "PC1", "to": f"10.{x}.5.2"})],
           ref(SW1=f"int range g0/1 - {n};channel-group {g} mode {m1};int po{g};switchport mode trunk;switchport trunk allowed vlan {v}", SW2=f"int range g0/1 - {n};channel-group {g} mode {m2};int po{g};switchport mode trunk;switchport trunk allowed vlan {v}"), "Both ends must use compatible modes of one protocol. Configure the trunk on the port-channel so that all members inherit the same settings.")

fam("cfg-ec3")
for k in range(3):
    g, h, x = rg.randrange(1, 30), rg.randrange(31, 60), oct2()
    m1, m2, pr = [("active", "passive", "lacp"), ("desirable", "desirable", "pagp"), ("on", "on", "on")][k]
    nm = {"lacp": "LACP", "pagp": "PAgP", "on": "static mode"}[pr]
    t = T({"SW1": SW(180, 120, "g0/1 g0/2 g0/3", "int vlan 1;shutdown", l3=True), "SW2": SW(460, 120, "g0/1 g0/2 g0/3", "int vlan 1;shutdown", l3=True)}, [f"SW1 g0/{i} SW2 g0/{i}" for i in (1, 2, 3)])
    config("H", "ec.l3 ec.negotiation", "145-148", f"Join two Layer 3 switches by a routed EtherChannel with {nm}.", t,
           [f"SW1 uses port-channel {g}, and SW2 port-channel {h}. Each contains G0/1 to G0/3.", f"SW1 has 10.{x}.99.1/30 and SW2 10.{x}.99.2/30 on the port-channel.", "SW1 can ping SW2, also when two links fail."],
           [C("a", f"SW1: Po{g} bundles three routed links", "etherchannel", 2, group=g, device="SW1", members=3, proto=pr, layer=3), C("b", f"SW2: Po{h} bundles three routed links", "etherchannel", 2, group=h, device="SW2", members=3, proto=pr, layer=3), C("i", "SW1 port-channel address", "iface", device="SW1", iface=f"po{g}", expect={"ip": f"10.{x}.99.1/30"}), C("f", "SW1 reaches SW2 with one link left", "ping", 2, fail=[["SW1", "g0/1"], ["SW1", "g0/2"]], **{"from": "SW1", "to": f"10.{x}.99.2"})],
           ref(SW1=f"int range g0/1 - 3;no switchport;channel-group {g} mode {m1};int po{g};ip address 10.{x}.99.1 {M30}", SW2=f"int range g0/1 - 3;no switchport;channel-group {h} mode {m2};int po{h};ip address 10.{x}.99.2 {M30}"), "The members become routed ports first, and the address goes on the port-channel. The group numbers do not need to match between switches.")

fam("cfg-stp")
for k in range(4):
    a, b = vl(2)
    r1, r2 = [("SW1", "SW2"), ("SW2", "SW3"), ("SW3", "SW1"), ("SW1", "SW3")][k]
    rapid = k % 2 == 0
    tr = f"vlan {a},{b};int range g0/1 - 2;switchport mode trunk"
    mac = rg.sample(["0c31.0000.0900", "0c31.0000.0500", "0c31.0000.0100"], 3)
    low = ("SW1", "SW2", "SW3")[mac.index("0c31.0000.0100")]
    t = T({"SW1": SW(320, 60, "g0/1 g0/2", tr, mac=mac[0]), "SW2": SW(140, 240, "g0/1 g0/2 g0/3", tr + f";int g0/3;switchport mode access;switchport access vlan {a}", mac=mac[1]), "SW3": SW(500, 240, "g0/1 g0/2", tr, mac=mac[2]), "PC1": PC(140, 380, "10.10.10.10/24", "10.10.10.1")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 SW3 g0/1", "SW2 g0/2 SW3 g0/2", "SW2 g0/3 PC1 e0"])
    pa, pb = 4096 * rg.randrange(1, 4), 4096 * rg.randrange(1, 4)
    cfgs = {s: [] for s in ("SW1", "SW2", "SW3")}
    for s in cfgs:
        if rapid:
            cfgs[s].append("spanning-tree mode rapid-pvst")
    cfgs[r1].append(f"spanning-tree vlan {a} priority {pa}")
    cfgs[r2].append(f"spanning-tree vlan {b} priority {pb}")
    cfgs["SW2"].append("int g0/3;spanning-tree portfast;spanning-tree bpduguard enable")
    config("H", "stp.config stp.root_election stp.toolkit stp.bridge_id" + (" stp.rstp" if rapid else ""), "112-114,122-133", "Distribute the spanning-tree root role over the VLANs.", t,
           [f"{r1} is root for VLAN {a} with the exact priority {pa}.", f"{r2} is root for VLAN {b} with the exact priority {pb}."] + (["All switches run Rapid PVST+."] if rapid else []) + ["SW2 G0/3 uses PortFast and BPDU Guard."],
           ([C("ra", f"{r1} is root for VLAN {a} with priority {pa}", "config", 2, device=r1, regex=rf"spanning-tree vlan {a} priority {pa}$"), C("rb", f"{r2} is root for VLAN {b} with priority {pb}", "config", 2, device=r2, regex=rf"spanning-tree vlan {b} priority {pb}$")]
            + [C(f"z{i}", f"{r} is root for VLAN {v}", "stp_root", device=r, vlan=v, **({"preserve": True} if r == low else {})) for i, (r, v) in enumerate(((r1, a), (r2, b)))]
            + ([C(f"m{s}", f"{s} runs Rapid PVST+", "stp_mode", device=s, mode="rapid-pvst") for s in cfgs] if rapid else []) + [C("pf", "SW2 G0/3 has PortFast and BPDU Guard", "iface", device="SW2", iface="g0/3", expect={"portfast": True, "bpduguard": True, "up": True})]),
           ref(**{s: ";".join(c) for s, c in cfgs.items() if c}), "The lowest priority wins, so a priority below the default of 32768 moves the role for that VLAN. Edge ports get PortFast and BPDU Guard.")

fam("cfg-stp-cost")
for k in range(3):
    v = vl(1)[0]
    tr = f"vlan {v};int range g0/1 - 2;switchport mode trunk"
    t = T({"SW1": SW(320, 60, "g0/1 g0/2", tr + f";spanning-tree vlan {v} priority 4096", mac="0c71.0000.0100"), "SW2": SW(140, 240, "g0/1 g0/2", tr, mac="0c71.0000.0200"), "SW3": SW(500, 240, "g0/1 g0/2", tr, mac="0c71.0000.0300")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 SW3 g0/1", "SW2 g0/2 SW3 g0/2"])
    sw, p, q = [("SW3", "g0/1", "g0/2"), ("SW2", "g0/1", "g0/2"), ("SW3", "g0/1", "g0/2")][k]
    cost = rg.randrange(20, 90)
    config("H", "stp.config stp.root_cost stp.root_port", "115-119,123-126", f"SW1 stays root for VLAN {v}. {sw} must reach it through the other access switch.", t,
           [f"{sw} {q.upper()} is its root port in VLAN {v}.", f"Use a port cost of {cost} for VLAN {v} only, on one interface of {sw}.", "SW1 stays the root bridge."],
           [C("r", f"{sw} {q.upper()} is the root port", "stp_port", 3, device=sw, iface=q, vlan=v, role="Root"), C("c", f"Cost {cost} is set for VLAN {v} on {sw} {p.upper()}", "config", 2, device=sw, iface=p, regex=rf"spanning-tree vlan {v} cost {cost}$"), C("k", "SW1 stays root", "stp_root", preserve=True, device="SW1", vlan=v)],
           ref(**{sw: f"int {p};spanning-tree vlan {v} cost {cost}"}), f"The path through the other switch costs 4 + 4 = 8, so a direct port cost of {cost} makes it the better path.")

fam("cfg-ospf")
for k in range(4):
    a, b, pid = oct2(2) + [rg.randrange(2, 60)]
    n = 100 + k
    rid = [f"{i}.{i}.{i}.{i}" for i in rg.sample(range(1, 200), 3)]
    style = k % 2
    t = T({"R1": R(120, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.12.1 {M30};no shut;int g0/1;ip address 192.168.{a}.1 {M24};no shut"), "R2": R(320, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.12.2 {M30};no shut;int g0/1;ip address 10.{n}.23.1 {M30};no shut"), "R3": R(520, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.23.2 {M30};no shut;int g0/1;ip address 192.168.{b}.1 {M24};no shut"), "PC1": PC(120, 280, f"192.168.{a}.10/24", f"192.168.{a}.1"), "PC3": PC(520, 280, f"192.168.{b}.10/24", f"192.168.{b}.1")}, ["R1 g0/0 R2 g0/0", "R2 g0/1 R3 g0/0", "R1 g0/1 PC1 e0", "R3 g0/1 PC3 e0"])
    intf = lambda r, *i: f"router ospf {pid};router-id {rid[r]};" + ("passive-interface g0/1;" if r != 1 else "") + ";".join(f"int {x};ip ospf {pid} area 0" for x in i)
    nets = lambda r, *w: f"router ospf {pid};router-id {rid[r]};" + ";".join(f"network {x} area 0" for x in w) + (";passive-interface g0/1" if r != 1 else "")
    r_i = ref(R1=intf(0, "g0/0", "g0/1"), R2=intf(1, "g0/0", "g0/1"), R3=intf(2, "g0/0", "g0/1"))
    r_n = ref(R1=nets(0, f"10.{n}.12.0 0.0.0.3", f"192.168.{a}.0 0.0.0.255"), R2=nets(1, f"10.{n}.12.0 0.0.0.3", f"10.{n}.23.0 0.0.0.3"), R3=nets(2, f"10.{n}.23.0 0.0.0.3", f"192.168.{b}.0 0.0.0.255"))
    ck = [C(f"r{i + 1}", f"R{i + 1} router ID is {rid[i]}", "ospf", device=f"R{i + 1}", rid=rid[i]) for i in range(3)] + [C("n1", "R1-R2 adjacency is FULL", "ospf_nbr", device="R1", peer="R2"), C("n2", "R2-R3 adjacency is FULL", "ospf_nbr", device="R2", peer="R3"), C("l1", "R1 LAN is passive", "ospf", device="R1", passive=["g0/1"]), C("l3", "R3 LAN is passive", "ospf", device="R3", passive=["g0/1"]), C("p", "PC1 reaches PC3", "ping", 2, **{"from": "PC1", "to": f"192.168.{b}.10"})]
    if style:
        ck.append(C("st", "R1 activates OSPF on its interfaces", "config", device="R1", iface="g0/0", regex=rf"ip ospf {pid} area 0"))
    config("H", "ospf.config ospf.rid ospf.neighbor_states", "166,172-181", "Deploy single-area OSPF on three routers" + (" with interface commands instead of network commands." if style else "."), t,
           [f"Run OSPF process {pid} in area 0 on R1, R2 and R3.", f"The router IDs are {rid[0]}, {rid[1]} and {rid[2]} in this order.", "Both LANs are advertised, but no hellos are sent to them."] + (["Activate OSPF with `ip ospf` under each interface."] if style else []) + ["PC1 can ping PC3."], ck, r_i if style else r_n, "Every transit link and LAN joins area 0. A passive interface is still advertised, but it sends no hellos.", alt=[] if style else [r_i])

fam("cfg-ospf-dr")
for k in range(3):
    x = oct2()
    o = rg.sample([1, 2, 3], 3)
    dr, bdr, out = (f"R{i}" for i in o)
    rb = rg.choice([1000, 10000, 100000])
    t = T({f"R{i}": R(-80 + 200 * i, 60, "g0/0", f"int g0/0;ip address 10.{x}.77.{i} {M24};no shut") for i in (1, 2, 3)} | {"SW1": SW(320, 200, "g0/1 g0/2 g0/3")}, [f"R{i} g0/0 SW1 g0/{i}" for i in (1, 2, 3)])
    pri = {dr: 200, bdr: 100, out: 0}
    config("H", "ospf.dr_bdr ospf.cost ospf.network_types", "175-177,183-188", "Control the DR election on a shared OSPF segment.", t,
           [f"All routers run OSPF area 0 on 10.{x}.77.0/24.", f"{dr} is the DR, {bdr} is the BDR, and {out} can never be elected.", f"The reference bandwidth is {rb} on every router."],
           [C("a", f"{dr} is DR", "ospf_role", 2, device=dr, iface="g0/0", role="DR"), C("b", f"{bdr} is BDR", "ospf_role", 2, device=bdr, iface="g0/0", role="BDR"), C("c", f"{out} has priority 0", "iface", device=out, iface="g0/0", expect={"ospf_priority": 0}), C("n", f"{out} is FULL with {dr}", "ospf_nbr", device=out, peer=dr)] + [C(f"w{i}", f"R{i} reference bandwidth {rb}", "ospf", device=f"R{i}", ref_bw=rb) for i in (1, 2, 3)],
           ref(**{r: f"int g0/0;ip ospf priority {p};router ospf 1;auto-cost reference-bandwidth {rb};network 10.{x}.77.0 0.0.0.255 area 0" for r, p in pri.items()}), "Set the priorities before OSPF starts, or clear the process afterwards, because the election is not preemptive. Priority 0 excludes a router.")

fam("cfg-hsrp")
for k in range(4):
    x, g, ver = oct2(), rg.randrange(2, 200), 1 + k % 2
    if ver == 2 and k == 3:
        g = rg.randrange(300, 4000)
    act, sby = ("R1", "R2") if k < 2 else ("R2", "R1")
    pr = rg.choice([110, 130, 150, 200])
    t = T({"R1": R(160, 60, "g0/0", f"int g0/0;ip address 10.{x}.0.2 {M24};no shut"), "R2": R(480, 60, "g0/0", f"int g0/0;ip address 10.{x}.0.3 {M24};no shut"), "SW1": SW(320, 180, "g0/1 g0/2 g0/3"), "PC1": PC(320, 320, f"10.{x}.0.50/24", f"10.{x}.0.1")}, ["R1 g0/0 SW1 g0/1", "R2 g0/0 SW1 g0/2", "SW1 g0/3 PC1 e0"])
    v = "standby version 2;" if ver == 2 else ""
    config("H", "fhrp.hsrp fhrp.concepts", "190-196", f"Protect the default gateway of {rg.choice(SITES)} with HSRP.", t,
           [f"HSRP version {ver}, group {g}, virtual address 10.{x}.0.1.", f"{act} is active with priority {pr} and takes the role back after a failure.", f"{sby} is standby with the default priority.", "PC1 can ping its gateway, also when the active router fails."],
           [C("a", f"{act} is active and preempts", "hsrp", 2, device=act, iface="g0/0", group=g, state="Active", vip=f"10.{x}.0.1", preempt=True, version=ver), C("s", f"{sby} is standby", "hsrp", 2, device=sby, iface="g0/0", group=g, state="Standby", vip=f"10.{x}.0.1", version=ver), C("pr", f"{act} priority is {pr}", "config", device=act, iface="g0/0", regex=rf"standby {g} priority {pr}$"), C("f", f"PC1 reaches the gateway after {act} fails", "ping", 2, fail=[[act, "g0/0"]], **{"from": "PC1", "to": f"10.{x}.0.1"})],
           ref(**{act: f"int g0/0;{v}standby {g} ip 10.{x}.0.1;standby {g} priority {pr};standby {g} preempt", sby: f"int g0/0;{v}standby {g} ip 10.{x}.0.1"}), "Version, group and virtual address must match on both routers. Preemption lets the higher priority take the role back.")

# ================================================================== troubleshooting
fam("ts-trunk")
for k in range(4):
    a, b = vl(2)
    x, y = oct2(2)
    fault = ["allowed", "missing", "native", "access"][k]
    ac = f"int g0/2;switchport mode access;switchport access vlan {a};int g0/3;switchport mode access;switchport access vlan {b}"
    c1 = f"int g0/1;switchport mode trunk;switchport trunk allowed vlan {a},{b}" + (f";switchport trunk native vlan {b}" if fault == "native" else "")
    c2 = f"int g0/1;switchport mode trunk;switchport trunk allowed vlan {a},{b}" + (f";switchport trunk native vlan {b}" if fault == "native" else "")
    causes = {"allowed": f"VLAN {b} is not allowed on SW2's end of the trunk", "missing": f"VLAN {b} does not exist on SW2", "native": "The native VLANs of the trunk do not match", "access": f"PC4's port is in VLAN {a} instead of VLAN {b}"}
    if fault == "allowed":
        c2 = f"int g0/1;switchport mode trunk;switchport trunk allowed vlan {a}"
    if fault == "native":
        c2 = c2.replace(f"native vlan {b}", f"native vlan {a}")
    ac2 = ac.replace(f"switchport access vlan {b}", f"switchport access vlan {a}") if fault == "access" else ac
    cfg2 = [f"vlan {a},{b}", c2, ac2] + ([f"no vlan {b}"] if fault == "missing" else [])
    t = T({"SW1": SW(200, 100, "g0/1 g0/2 g0/3", f"vlan {a},{b}", c1, ac), "SW2": SW(460, 100, "g0/1 g0/2 g0/3", *cfg2), "PC1": PC(120, 260, f"10.{x}.1.1/24", f"10.{x}.1.254"), "PC2": PC(280, 260, f"10.{y}.2.1/24", f"10.{y}.2.254"), "PC3": PC(400, 260, f"10.{x}.1.2/24", f"10.{x}.1.254"), "PC4": PC(560, 260, f"10.{y}.2.2/24", f"10.{y}.2.254")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 PC1 e0", "SW1 g0/3 PC2 e0", "SW2 g0/2 PC3 e0", "SW2 g0/3 PC4 e0"])
    fix = {"allowed": f"int g0/1;switchport trunk allowed vlan add {b}", "missing": f"vlan {b}", "native": f"int g0/1;switchport trunk native vlan {b}", "access": f"int g0/3;switchport access vlan {b}"}[fault]
    ck = [C("p", "PC2 reaches PC4", "ping", 3, **{"from": "PC2", "to": f"10.{y}.2.2"})]
    if fault == "native":
        ck += [C("q", "PC1 reaches PC3", "ping", 2, **{"from": "PC1", "to": f"10.{x}.1.2"}), C("n", f"SW2's native VLAN is {b}", "iface", device="SW2", iface="g0/1", expect={"native": b, "mode": "trunk"})]
    else:
        ck += [C("k", "PC1 still reaches PC3", "ping", preserve=True, **{"from": "PC1", "to": f"10.{x}.1.2"}), C("k2", "SW1's trunk stays restricted", "iface", preserve=True, device="SW1", iface="g0/1", expect={"allowed": f"{a},{b}"})]
    others = [v for f, v in causes.items() if f != fault]
    trouble("vlan.trunk vlan.native" if fault == "native" else "vlan.trunk vlan.access", "81-92", (f"Neither VLAN works between the switches. SW1's trunk settings follow the design, native VLAN {b}." if fault == "native" else f"VLAN {a} works between the switches, but PC2 cannot reach PC4 in VLAN {b}. SW1 is configured as designed.") + " Find the cause on SW2, repair it and verify.", t,
            ["PC2 can ping PC4."] + (["PC1 can ping PC3."] if fault == "native" else [f"VLAN {a} keeps working.", "The trunk stays restricted on SW1."]), [causes[fault]] + others + ["The trunk is operating as an access link"], ck,
            ref(SW2=fix + ";end;show interfaces trunk;show vlan brief", PC2=f"ping 10.{y}.2.2"), [("Displayed VLANs or trunks on SW2", ["SW2"], r"^(do )?sh\S* (vl|int\S*.* (tr|sw))", None), ("Tested end to end", ["PC1", "PC2", "PC3", "PC4"], r"ping 10\.", PING)], causes[fault] + ". A VLAN crosses a trunk only when it exists on both switches, is allowed on both ends and the native VLANs agree. The host port must be in the same VLAN.")

fam("ts-ivr")
for k in range(4):
    a, b = vl(2)
    x = oct2()
    fault = ["tag", "shut", "mask", "trunk"][k]
    causes = {"tag": f"The sub-interface for VLAN {b} uses the wrong VLAN tag", "shut": "R1 G0/0 is shut down", "mask": f"The sub-interface for VLAN {b} has the wrong mask", "trunk": "SW1 G0/1 is an access port instead of a trunk"}
    tag = b + 1 if fault == "tag" else b
    # PC2 is .200, so a /25 mask on the gateway puts it outside the gateway's subnet
    mb = "255.255.255.128" if fault == "mask" else M24
    r = ("" if fault == "shut" else "int g0/0;no shut;") + f"int g0/0.{a};encapsulation dot1q {a};ip address 10.{x}.1.1 {M24};int g0/0.{b};encapsulation dot1q {tag};ip address 10.{x}.2.1 {mb}"
    t = T({"R1": R(320, 40, "g0/0", r), "SW1": SW(320, 160, "g0/1 g0/2 g0/3", f"vlan {a},{b}", "int g0/1;switchport mode " + ("access" if fault == "trunk" else "trunk"), f"int g0/2;switchport mode access;switchport access vlan {a};int g0/3;switchport mode access;switchport access vlan {b}"), "PC1": PC(200, 300, f"10.{x}.1.10/24", f"10.{x}.1.1"), "PC2": PC(440, 300, f"10.{x}.2.200/24", f"10.{x}.2.1")}, ["R1 g0/0 SW1 g0/1", "SW1 g0/2 PC1 e0", "SW1 g0/3 PC2 e0"])
    both = fault in ("shut", "trunk")
    fix = {"tag": ("R1", f"int g0/0.{b};encapsulation dot1q {b}"), "shut": ("R1", "int g0/0;no shutdown"), "mask": ("R1", f"int g0/0.{b};ip address 10.{x}.2.1 {M24}"), "trunk": ("SW1", "int g0/1;switchport mode trunk")}[fault]
    ck = [C("g", "PC2 reaches its gateway", "ping", 2, **{"from": "PC2", "to": f"10.{x}.2.1"}), C("p", "PC2 reaches PC1", "ping", 2, **{"from": "PC2", "to": f"10.{x}.1.10"})] + ([] if both else [C("k", "PC1 still reaches its gateway", "ping", preserve=True, **{"from": "PC1", "to": f"10.{x}.1.1"})])
    trouble("ivr.roas vlan.trunk", "93-97", ("No PC reaches its gateway." if both else "PC1 reaches its gateway, but PC2 does not reach its own.") + f" The gateways are 10.{x}.1.1/24 (VLAN {a}) and 10.{x}.2.1/24 (VLAN {b}). The PCs are correct. Find the cause, repair it and verify.", t,
            ["PC2 can ping its gateway and PC1."] + ([] if both else ["PC1 keeps working."]), [causes[fault]] + [v for f, v in causes.items() if f != fault] + [f"VLAN {b} does not exist on SW1"], ck,
            ref(**{fix[0]: fix[1] + ";end;" + ("show ip interface brief" if fix[0] == "R1" else "show interfaces trunk"), "PC2": f"ping 10.{x}.1.10"}), [("Displayed status or configuration", ["R1", "SW1"], r"^(do )?sh\S* (run|ip int|int|vl)", None), ("Tested from a PC", ["PC1", "PC2"], r"ping 10\.", PING)], causes[fault] + ". Router-on-a-stick needs an enabled physical interface, a trunk on the switch, and the correct tag and mask on every sub-interface.")

fam("ts-svi")
for k in range(3):
    a, b = vl(2)
    x = oct2()
    fault = ["routing", "shut", "port"][k]
    causes = {"routing": "`ip routing` is missing on DSW", "shut": f"The SVI of VLAN {b} is shut down", "port": f"No port is active in VLAN {b}, because PC2's port is in VLAN {a}"}
    cfg = [f"vlan {a},{b}", f"int g0/1;switchport mode access;switchport access vlan {a};int g0/2;switchport mode access;switchport access vlan {a if fault == 'port' else b}", f"int vlan {a};ip address 10.{x}.1.1 {M24};no shut;int vlan {b};ip address 10.{x}.2.1 {M24}" + ("" if fault == "shut" else ";no shut")] + ([] if fault == "routing" else ["ip routing"])
    t = T({"DSW": SW(320, 80, "g0/1 g0/2 g0/3", *cfg, l3=True), "PC1": PC(220, 240, f"10.{x}.1.10/24", f"10.{x}.1.1"), "PC2": PC(420, 240, f"10.{x}.2.10/24", f"10.{x}.2.1")}, ["DSW g0/1 PC1 e0", "DSW g0/2 PC2 e0"])
    fix = {"routing": "ip routing", "shut": f"int vlan {b};no shutdown", "port": f"int g0/2;switchport access vlan {b}"}[fault]
    trouble("ivr.svi", "98-104", f"PC1 (VLAN {a}) and PC2 (VLAN {b}) cannot reach each other through DSW. PC1 reaches its own gateway. Find the cause, repair it and verify.", t, ["PC1 can ping PC2.", "PC1 keeps its gateway."], [causes[fault]] + [v for f, v in causes.items() if f != fault] + [f"VLAN {b} does not exist", "PC2 has the wrong gateway"],
            [C("p", "PC1 reaches PC2", "ping", 3, **{"from": "PC1", "to": f"10.{x}.2.10"}), C("k", "PC1 still reaches its gateway", "ping", preserve=True, **{"from": "PC1", "to": f"10.{x}.1.1"})],
            ref(DSW=fix + ";end;show ip interface brief;show ip route", PC1=f"ping 10.{x}.2.10"), [("Displayed interfaces, VLANs or routes on DSW", ["DSW"], r"^(do )?sh\S* (vl|ip|int|run)", None), ("Tested between the PCs", ["PC1", "PC2"], r"ping 10\.", PING)], causes[fault] + ". Inter-VLAN routing on a switch needs `ip routing`, enabled SVIs and at least one active port in each VLAN.")

fam("ts-static")
for k in range(4):
    a, b, n = oct2(2) + [130 + k]
    fault = ["nexthop", "missing", "mask", "lpm"][k]
    causes = {"nexthop": f"R2 has the wrong next hop for 172.21.{a}.0/24", "missing": f"R3 has no route to 172.21.{a}.0/24", "mask": f"R1's static route to 172.21.{b}.0 has a /25 mask that does not cover PC3", "lpm": f"A more specific host route on R2 sends PC3's traffic back to R1"}
    r1 = f"ip route 172.21.{b}.0 " + ("255.255.255.128" if fault == "mask" else M24) + f" 10.{n}.0.2"
    r2 = f"ip route 172.21.{a}.0 {M24} 10.{n}.0.{6 if fault == 'nexthop' else 1};ip route 172.21.{b}.0 {M24} 10.{n}.0.6" + (f";ip route 172.21.{b}.200 255.255.255.255 10.{n}.0.1" if fault == "lpm" else "")
    r3 = "" if fault == "missing" else f"ip route 172.21.{a}.0 {M24} 10.{n}.0.5"
    t = T({"R1": R(120, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 172.21.{a}.1 {M24};no shut", r1), "R2": R(320, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.2 {M30};no shut;int g0/1;ip address 10.{n}.0.5 {M30};no shut", r2), "R3": R(520, 120, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.6 {M30};no shut;int g0/1;ip address 172.21.{b}.1 {M24};no shut", r3), "PC1": PC(120, 280, f"172.21.{a}.10/24", f"172.21.{a}.1"), "PC3": PC(520, 280, f"172.21.{b}.200/24", f"172.21.{b}.1")}, ["R1 g0/0 R2 g0/0", "R2 g0/1 R3 g0/0", "R1 g0/1 PC1 e0", "R3 g0/1 PC3 e0"])
    dev, fix = {"nexthop": ("R2", f"no ip route 172.21.{a}.0 {M24} 10.{n}.0.6;ip route 172.21.{a}.0 {M24} 10.{n}.0.1"), "missing": ("R3", f"ip route 172.21.{a}.0 {M24} 10.{n}.0.5"), "mask": ("R1", f"no ip route 172.21.{b}.0 255.255.255.128 10.{n}.0.2;ip route 172.21.{b}.0 {M24} 10.{n}.0.2"), "lpm": ("R2", f"no ip route 172.21.{b}.200 255.255.255.255 10.{n}.0.1")}[fault]
    ck = [C("p", "PC1 reaches PC3", "ping", 3, **{"from": "PC1", "to": f"172.21.{b}.200"})]
    if fault == "nexthop":
        ck.append(C("r", "R2 reaches PC1's LAN only through R1", "route", 2, device="R2", prefix=f"172.21.{a}.0/24", nh=f"10.{n}.0.1"))
    if fault == "lpm":
        ck.append(C("r", "The wrong host route is removed", "config", 2, device="R2", regex=rf"172\.21\.{b}\.200 255\.255\.255\.255 10\.{n}\.0\.1", absent=True))
    ck.append(C("k", "R2 still routes PC3's LAN to R3", "route", preserve=True, device="R2", prefix=f"172.21.{b}.0/24", nh=f"10.{n}.0.6"))
    trouble("rt.static rt.lpm ip.packet_life" if fault == "lpm" else "rt.static ip.packet_life rt.fundamentals", "50-66", "PC1 cannot ping PC3. Every interface is up and correctly addressed. Find the cause, repair it and verify. Leave no incorrect route behind.", t, ["PC1 can ping PC3.", "No incorrect static route remains."], [causes[fault]] + [v for f, v in causes.items() if f != fault] + ["PC3 has the wrong default gateway"], ck,
            ref(**{dev: fix + ";end;show ip route", "PC1": f"ping 172.21.{b}.200"}), [("Displayed a routing table", ["R1", "R2", "R3"], r"^(do )?sh\S* ip ro", None), ("Tested end to end", ["PC1", "PC3"], r"(ping|trac\S*) 172\.21\.", None)], causes[fault] + ". Check the route in each direction on every router, and remember that the longest prefix wins.")

fam("ts-ospf")
for k in range(5):
    a, b, n = oct2(2) + [160 + k]
    fault = ["area", "passive", "timer", "mask", "rid"][k]
    causes = {"area": "R2 places the link in area 1", "passive": "R2's G0/0 is passive", "timer": "R2 G0/0 uses a hello interval of 5 seconds", "mask": "R2 G0/0 has a different subnet mask", "rid": "Both routers use the same router ID"}
    r2i = f"int g0/0;ip address 10.{n}.0.2 " + ("255.255.255.248" if fault == "mask" else M30) + ";no shut" + (";ip ospf hello-interval 5" if fault == "timer" else "")
    r2o = f"router ospf 1;router-id {'1.1.1.1' if fault == 'rid' else '2.2.2.2'};network 10.{n}.0.0 0.0.0.7 area {1 if fault == 'area' else 0};network 192.168.{b}.0 0.0.0.255 area {1 if fault == 'area' else 0};passive-interface g0/1" + (";passive-interface g0/0" if fault == "passive" else "")
    t = T({"R1": R(140, 100, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 192.168.{a}.1 {M24};no shut;router ospf 9;router-id 1.1.1.1;network 10.{n}.0.0 0.0.0.7 area 0;network 192.168.{a}.0 0.0.0.255 area 0;passive-interface g0/1"), "R2": R(500, 100, "g0/0 g0/1", r2i + f";int g0/1;ip address 192.168.{b}.1 {M24};no shut", r2o), "PC1": PC(140, 260, f"192.168.{a}.10/24", f"192.168.{a}.1"), "PC2": PC(500, 260, f"192.168.{b}.10/24", f"192.168.{b}.1")}, ["R1 g0/0 R2 g0/0", "R1 g0/1 PC1 e0", "R2 g0/1 PC2 e0"])
    fix = {"area": f"router ospf 1;no network 10.{n}.0.0 0.0.0.7 area 1;no network 192.168.{b}.0 0.0.0.255 area 1;network 10.{n}.0.0 0.0.0.7 area 0;network 192.168.{b}.0 0.0.0.255 area 0", "passive": "router ospf 1;no passive-interface g0/0", "timer": "int g0/0;no ip ospf hello-interval", "mask": f"int g0/0;ip address 10.{n}.0.2 {M30}", "rid": "router ospf 1;router-id 2.2.2.2;end;clear ip ospf process"}[fault]
    trouble("ospf.adjacency ospf.neighbor_states" + (" ospf.rid" if fault == "rid" else " ospf.config"), "166,172-181,188-189", f"R1 and R2 do not become OSPF neighbours. R1 follows the design: area 0, default timers, 10.{n}.0.0/30 on the link" + (", router ID 1.1.1.1. R2 must use 2.2.2.2." if fault == "rid" else ".") + " The fault is on R2. Find it, repair it and verify.", t, ["R1 and R2 are FULL in area 0.", "PC1 can ping PC2.", "The LANs stay passive."], [causes[fault]] + [v for f, v in causes.items() if f != fault][:3] + [("The process IDs do not match", "pid-match")],
            [C("n", "R1-R2 adjacency is FULL", "ospf_nbr", 2, device="R1", peer="R2"), C("p", "PC1 reaches PC2", "ping", 2, **{"from": "PC1", "to": f"192.168.{b}.10"}), C("k", "R1's LAN stays passive", "ospf", preserve=True, device="R1", passive=["g0/1"])],
            ref(R2=fix + ("" if fault == "rid" else ";end") + ";show ip ospf neighbor", PC1=f"ping 192.168.{b}.10"), [("Displayed OSPF neighbours", ["R1", "R2"], r"^(do )?sh\S* ip ospf n", "FULL"), ("Tested end to end", ["PC1", "PC2"], r"ping 192\.168\.", PING)], causes[fault] + ". Neighbours need the same area, subnet, mask and timers, unique router IDs, and hellos that are not suppressed. Process IDs are local.")

fam("ts-hsrp")
for k in range(4):
    x, g = oct2(), rg.randrange(5, 90)
    fault = ["group", "vip", "version", "preempt"][k]
    causes = {"group": "R2 uses a different HSRP group number", "vip": "R2 protects a different virtual IP address", "version": "R2 runs a different HSRP version", "preempt": "R1 does not preempt, so it stays standby after its return"}
    r1 = f"int g0/0;ip address 10.{x}.0.2 {M24};no shut;standby {g} ip 10.{x}.0.1;standby {g} priority 150" + ("" if fault == "preempt" else f";standby {g} preempt")
    g2, vip2 = (g + 1 if fault == "group" else g), (f"10.{x}.0.9" if fault == "vip" else f"10.{x}.0.1")
    r2 = f"int g0/0;ip address 10.{x}.0.3 {M24};no shut;" + ("standby version 2;" if fault == "version" else "") + f"standby {g2} ip {vip2}" + (f";standby {g2} priority 200;standby {g2} preempt" if fault == "preempt" else "")
    t = T({"R1": R(160, 60, "g0/0", r1), "R2": R(480, 60, "g0/0", r2), "SW1": SW(320, 180, "g0/1 g0/2 g0/3"), "PC1": PC(320, 320, f"10.{x}.0.50/24", f"10.{x}.0.1")}, ["R1 g0/0 SW1 g0/1", "R2 g0/0 SW1 g0/2", "SW1 g0/3 PC1 e0"])
    if fault == "preempt":
        causes["preempt"] = "R2 has a higher priority with preemption, and R1 does not preempt"
    fx = {"group": f"int g0/0;no standby {g2} ip {vip2};standby {g} ip 10.{x}.0.1", "vip": f"int g0/0;standby {g} ip 10.{x}.0.1", "version": "int g0/0;standby version 1", "preempt": f"int g0/0;standby {g} priority 90"}[fault]
    rf = ref(R1=f"int g0/0;standby {g} preempt", R2=fx + ";end;show standby brief", PC1=f"ping 10.{x}.0.1") if fault == "preempt" else ref(R2=fx + ";end;show standby brief", PC1=f"ping 10.{x}.0.1")
    ck = [C("s", f"R2 is standby in group {g}", "hsrp", 2, device="R2", iface="g0/0", group=g, state="Standby", vip=f"10.{x}.0.1", version=1)]
    if fault == "preempt":
        ck += [C("a", f"R1 is active and preempts in group {g}", "hsrp", 2, device="R1", iface="g0/0", group=g, state="Active", preempt=True), C("k", "R1 keeps priority 150", "config", preserve=True, device="R1", iface="g0/0", regex=rf"standby {g} priority 150$")]
    else:
        ck += [C("f", "PC1 reaches the gateway when R1 fails", "ping", 2, fail=[["R1", "g0/0"]], preserve=fault != "vip", **{"from": "PC1", "to": f"10.{x}.0.1"}), C("k", "R1 stays active", "hsrp", preserve=True, device="R1", iface="g0/0", group=g, state="Active", vip=f"10.{x}.0.1")]
        if fault == "group":
            ck.append(C("g", f"Group {g2} is removed from R2", "config", device="R2", iface="g0/0", regex=f"standby {g2} ", absent=True))
        if fault == "vip" or fault == "version":
            pass
    trouble("fhrp.hsrp fhrp.concepts", "190-196", (f"R2 is active for 10.{x}.0.1, but R1 (priority 150) must be active in group {g}, and must take the role back whenever it returns. Do not change R1's priority." if fault == "preempt" else (f"PC1 loses its gateway 10.{x}.0.1 when R1 fails." if fault == "vip" else f"Both routers report themselves active for 10.{x}.0.1.") + f" R2 should be standby in HSRP version 1, group {g}. R1 is correct.") + " Find the cause, repair it and verify.", t,
            (["R1 is active and preempts.", "R2 is standby."] if fault == "preempt" else [f"R2 is standby for 10.{x}.0.1 in group {g}, version 1.", "R1 stays active."]), [causes[fault]] + [v for f, v in causes.items() if f != fault] + ["R1 and R2 are in different subnets"], ck, rf,
            [("Displayed HSRP status", ["R1", "R2"], r"^(do )?sh\S* stand", None), ("Tested the gateway", ["PC1"], r"ping 10\.", PING)], causes[fault] + ". Group, version and virtual address must match, and a takeover from a working router needs a higher priority plus preemption.")

fam("ts-ec")
for k in range(4):
    g, x, v = rg.randrange(1, 20), oct2(), vl(1)[0]
    fault = ["passive", "proto", "allowed", "shut"][k]
    causes = {"passive": "Both ends only respond, so nobody starts the negotiation", "proto": "The two ends use different negotiation protocols", "allowed": "SW2 G0/1 has a different allowed VLAN list from the other member", "shut": "SW2 G0/2 is shut down"}
    m1, m2 = {"passive": ("passive", "passive"), "proto": ("active", "desirable")}.get(fault, ("active", "active"))
    base = f"vlan {v};int g0/3;switchport mode access;switchport access vlan {v}"
    mk = lambda m: f"int range g0/1 - 2;switchport mode trunk;switchport trunk allowed vlan {v};channel-group {g} mode {m}"
    ex = {"allowed": f"int g0/1;switchport trunk allowed vlan 1,{v}", "shut": "int g0/2;shutdown"}.get(fault)
    t = T({"SW1": SW(180, 100, "g0/1 g0/2 g0/3", base, mk(m1)), "SW2": SW(460, 100, "g0/1 g0/2 g0/3", base, mk(m2), *([ex] if ex else [])), "PC1": PC(180, 260, f"10.{x}.6.1/24", f"10.{x}.6.254"), "PC2": PC(460, 260, f"10.{x}.6.2/24", f"10.{x}.6.254")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 SW2 g0/2", "SW1 g0/3 PC1 e0", "SW2 g0/3 PC2 e0"])
    fix = {"passive": f"int range g0/1 - 2;channel-group {g} mode active", "proto": f"int range g0/1 - 2;no channel-group;channel-group {g} mode active", "allowed": f"int g0/1;switchport trunk allowed vlan {v}", "shut": "int g0/2;no shutdown"}[fault]
    trouble("ec.negotiation ec.consistency", "138-144", f"Port-channel {g} should bundle both links with LACP and allow only VLAN {v}, but it does not. SW1 may not be changed. Find the cause on SW2, repair it and verify.", t, ["Both links are bundled with LACP on both switches.", "PC1 can ping PC2.", f"The trunk carries only VLAN {v}."], [causes[fault]] + [w for f, w in causes.items() if f != fault] + ["The channel-group numbers do not match"],
            [C("a", "SW1: two links bundled with LACP", "etherchannel", 2, device="SW1", group=g, members=2, proto="lacp"), C("b", "SW2: two links bundled with LACP", "etherchannel", 2, device="SW2", group=g, members=2, proto="lacp"), C("k", "PC1 reaches PC2", "ping", preserve=True, **{"from": "PC1", "to": f"10.{x}.6.2"})],
            ref(SW2=fix + ";end;show etherchannel summary", PC1=f"ping 10.{x}.6.2"), [("Displayed the EtherChannel summary", ["SW1", "SW2"], r"^(do )?sh\S* ether", r"\(SU\)"), ("Tested connectivity", ["PC1", "PC2"], r"ping 10\.", PING)], causes[fault] + ". One end must be active, both must use LACP, and every member needs the same settings and must be up.")

fam("ts-stp")
for k in range(3):
    v, x = vl(1)[0], oct2()
    fault = ["guard", "prio", "cost"][k]
    causes = {"guard": "BPDU Guard err-disabled SW2's uplink to SW1", "prio": "SW3 has a lower priority than SW1 and became root", "cost": "A high port cost on SW2 G0/1 makes SW2 use the path through SW3"}
    tr = f"vlan {v};int range g0/1 - 2;switchport mode trunk"
    t = T({"SW1": SW(320, 40, "g0/1 g0/2 g0/3", tr + f";int g0/3;switchport mode access;switchport access vlan {v}", f"spanning-tree vlan {v} priority 8192"), "SW2": SW(140, 220, "g0/1 g0/2 g0/3", tr + f";int g0/3;switchport mode access;switchport access vlan {v}", *(["int g0/1;spanning-tree bpduguard enable"] if fault == "guard" else ["int g0/1;spanning-tree cost 60"] if fault == "cost" else [])), "SW3": SW(500, 220, "g0/1 g0/2", tr, *([f"spanning-tree vlan {v} priority 4096"] if fault == "prio" else [])), "PC1": PC(140, 360, f"10.{x}.3.1/24", f"10.{x}.3.254"), "PC2": PC(320, -90, f"10.{x}.3.2/24", f"10.{x}.3.254")}, ["SW1 g0/1 SW2 g0/1", "SW1 g0/2 SW3 g0/1", "SW2 g0/2 SW3 g0/2", "SW2 g0/3 PC1 e0", "SW1 g0/3 PC2 e0"])
    dev, fix = {"guard": ("SW2", "int g0/1;no spanning-tree bpduguard enable;shutdown;no shutdown"), "prio": ("SW3", f"no spanning-tree vlan {v} priority 4096"), "cost": ("SW2", "int g0/1;no spanning-tree cost 60")}[fault]
    ck = {"guard": [C("r", "SW2 G0/1 is the root port again", "stp_port", 3, device="SW2", iface="g0/1", vlan=v, role="Root")], "prio": [C("r", "SW1 is root", "stp_root", 3, device="SW1", vlan=v)], "cost": [C("r", "SW2 G0/1 is the root port", "stp_port", 3, device="SW2", iface="g0/1", vlan=v, role="Root")]}[fault]
    trouble({"guard": "stp.toolkit stp.states stp.redundancy", "prio": "stp.root_election stp.bridge_id stp.config", "cost": "stp.root_cost stp.root_port stp.config"}[fault], "109-126", f"SW1 must be root for VLAN {v} with priority 8192, and SW2 must use its direct link G0/1 to reach it. Traffic works, but takes a detour over SW3. Find the cause, repair it and verify.", t, [f"SW1 is root for VLAN {v}, priority unchanged.", "SW2 uses G0/1 as its root port.", "PC1 can ping PC2."], [causes[fault]] + [w for f, w in causes.items() if f != fault] + ["SW2 G0/1 is administratively down", "The trunk between SW1 and SW2 does not allow the VLAN"],
            ck + [C("k", "SW1's priority stays 8192", "config", preserve=True, device="SW1", regex=rf"vlan {v} priority 8192$"), C("k2", "PC1 reaches PC2", "ping", preserve=True, **{"from": "PC1", "to": f"10.{x}.3.2"})],
            ref(**{dev: fix + ";end;show spanning-tree", "PC1": f"ping 10.{x}.3.2"}), [("Displayed spanning tree or interface status", ["SW1", "SW2", "SW3"], r"^(do )?sh\S* (span|int|ip int|run)", None), ("Tested connectivity", ["PC1", "PC2"], r"ping 10\.", PING)], causes[fault] + ". Check the root bridge first, then the root port of the switch that takes the detour, then the state of its uplink.")

fam("ts-floating")
for k in range(2):
    a, b, n = oct2(2) + [200 + k]
    bad = k == 0
    causes = ["The backup route has the same distance as the primary, so both are installed and traffic is shared", "The backup route points to R1's own address", "R2 has no route back to R1's LAN", "The primary route has distance 254", "The backup link G0/1 is shut down"] if bad else ["The backup route's distance is lower than the primary's, so the slow link is preferred", "The primary link is down", "R2 has no route back to R1's LAN", "The two routes have different masks", "R1 has a default route that is preferred"]
    r1 = f"ip route 172.22.{b}.0 {M24} 10.{n}.0.2" + (f";ip route 172.22.{b}.0 {M24} 10.{n}.0.6" if bad else f" 50;ip route 172.22.{b}.0 {M24} 10.{n}.0.6 20")
    t = T({"R1": R(120, 120, "g0/0 g0/1 g0/2", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 10.{n}.0.5 {M30};no shut;int g0/2;ip address 172.22.{a}.1 {M24};no shut", r1), "R2": R(460, 120, "g0/0 g0/1 g0/2", f"int g0/0;ip address 10.{n}.0.2 {M30};no shut;int g0/1;ip address 10.{n}.0.6 {M30};no shut;int g0/2;ip address 172.22.{b}.1 {M24};no shut", f"ip route 172.22.{a}.0 {M24} 10.{n}.0.1;ip route 172.22.{a}.0 {M24} 10.{n}.0.5 50"), "PC1": PC(120, 280, f"172.22.{a}.10/24", f"172.22.{a}.1"), "PC2": PC(460, 280, f"172.22.{b}.10/24", f"172.22.{b}.1")}, ["R1 g0/0 R2 g0/0", "R1 g0/1 R2 g0/1", "R1 g0/2 PC1 e0", "R2 g0/2 PC2 e0"])
    rf = f"no ip route 172.22.{b}.0 {M24} 10.{n}.0.6" + ("" if bad else f" 20;no ip route 172.22.{b}.0 {M24} 10.{n}.0.2 50;ip route 172.22.{b}.0 {M24} 10.{n}.0.2") + f";ip route 172.22.{b}.0 {M24} 10.{n}.0.6 50"
    trouble("dyn.floating dyn.ad_metric rt.static", "53-57,154-158", "R1 must use G0/0 for PC2's network, and G0/1 only when G0/0 fails. At the moment traffic uses G0/1 although G0/0 is up. R2 is correct. Find the cause on R1, repair it and verify.", t, ["R1 uses only 10.%d.0.2 while G0/0 is up." % n, "R1 uses 10.%d.0.6 when G0/0 fails." % n], causes,
            [C("a", "Only the primary next hop is installed", "route", 2, device="R1", prefix=f"172.22.{b}.0/24", nh=f"10.{n}.0.2"), C("b", "The backup takes over with a higher distance", "route_after_fail", 1, device="R1", prefix=f"172.22.{b}.0/24", nh=f"10.{n}.0.6", fail=[["R1", "g0/0"]], preserve=True), C("k", "PC1 reaches PC2", "ping", preserve=True, **{"from": "PC1", "to": f"172.22.{b}.10"})],
            ref(R1=rf + ";end;show ip route", PC1=f"ping 172.22.{b}.10"), [("Displayed the routing table on R1", ["R1"], r"^(do )?sh\S* ip ro", None), ("Tested end to end", ["PC1", "PC2"], r"(ping|trac\S*) 172\.22\.", None)], causes[0] + ". The lowest distance is installed, and equal distances are installed together. A floating route needs a higher distance than the primary.")

fam("ts-iface")
for k in range(3):
    x = oct2()
    fault = ["shut", "speed", "addr"][k]
    causes = {"shut": "R2 G0/0 is administratively down", "speed": "The two ends of the R1-R2 link use different speeds", "addr": "R2 G0/0 is addressed in a different subnet from R1 G0/0"}
    r2 = {"shut": f"int g0/0;ip address 10.{x}.0.2 {M30}", "speed": f"int g0/0;ip address 10.{x}.0.2 {M30};speed 100;no shut", "addr": f"int g0/0;ip address 10.{x}.0.6 {M30};no shut"}[fault]
    t = T({"R1": R(160, 100, "g0/0", f"int g0/0;ip address 10.{x}.0.1 {M30};speed 1000;no shut"), "R2": R(460, 100, "g0/0", r2)}, ["R1 g0/0 R2 g0/0"])
    fix = {"shut": "int g0/0;no shutdown", "speed": "int g0/0;speed 1000", "addr": f"int g0/0;ip address 10.{x}.0.2 {M30}"}[fault]
    trouble("ios.interfaces ip.addressing", "30-46", f"R1 (10.{x}.0.1/30, speed 1000) cannot ping R2, which must be 10.{x}.0.2/30. R1 is correct. Find the cause on R2, repair it and verify.", t, [f"R1 can ping 10.{x}.0.2.", "R1 is not changed."], [causes[fault]] + [w for f, w in causes.items() if f != fault] + ["R2 needs a static route to R1", "The cable is in the wrong port of R1"],
            [C("p", "R1 reaches R2", "ping", 2, **{"from": "R1", "to": f"10.{x}.0.2"}), C("u", "R2 G0/0 is up with the right address", "iface", 2, device="R2", iface="g0/0", expect={"up": True, "ip": f"10.{x}.0.2/30"}), C("k", "R1 G0/0 keeps its address", "iface", preserve=True, device="R1", iface="g0/0", expect={"ip": f"10.{x}.0.1/30"})],
            ref(R2=fix + f";end;show ip interface brief;ping 10.{x}.0.1"), [("Displayed interface status", ["R1", "R2"], r"^(do )?sh\S* (ip int|int)", None), ("Tested the link", ["R1", "R2"], r"ping 10\.", r"!|percent")], causes[fault] + ". Administratively down means shutdown is applied, down/down fits a speed mismatch or cable fault, and up/up with no reply points to addressing.")

# ================================================================== full labs
fam("lab-campus")
for k in range(3):
    a, b = vl(2)
    x = oct2()
    na, nb = rg.sample(NAMES, 2)
    pr, m1, m2, nm = [("lacp", "active", "passive", "LACP"), ("pagp", "desirable", "auto", "PAgP"), ("lacp", "active", "active", "LACP")][k]
    g = rg.randrange(1, 40)
    t = T({"DSW": SW(340, 40, "g0/1 g0/2 g0/3 g1/0", l3=True, mac="0c81.0000.0900"), "ASW": SW(340, 220, "g0/1 g0/2 g0/3 g0/4", mac="0c81.0000.0100"), "R1": R(340, -120, "g0/0", f"int g0/0;ip address 10.254.{x}.1 {M30};no shut;int lo0;ip address 192.0.2.{50 + k} 255.255.255.255;ip route 10.{x}.0.0 255.255.0.0 10.254.{x}.2"), "PC1": PC(240, 380, f"10.{x}.10.10/24", f"10.{x}.10.1"), "PC2": PC(440, 380, f"10.{x}.20.10/24", f"10.{x}.20.1")}, ["DSW g0/1 ASW g0/1", "DSW g0/2 ASW g0/2", "ASW g0/3 PC1 e0", "ASW g0/4 PC2 e0", "DSW g1/0 R1 g0/0"])
    vv = f"vlan {a};name {na};vlan {b};name {nb}"
    lab("vlan.trunk ivr.svi ec.negotiation stp.config stp.toolkit", "81-104,122-126,136-144", f"Build the switched network of {rg.choice(SITES)}. R1 is complete.", t,
        [f"VLANs {a} ({na}) and {b} ({nb}) exist on both switches.", f"G0/1-2 of both switches form port-channel {g} with {nm}. It is a trunk for VLANs {a} and {b} only.", f"ASW G0/3 is an access port in VLAN {a} and G0/4 in VLAN {b}, both with PortFast and BPDU Guard.", f"DSW is the spanning-tree root for both VLANs (any valid priority below the default).", f"DSW has SVIs 10.{x}.10.1/24 (VLAN {a}) and 10.{x}.20.1/24 (VLAN {b}), the routed port G1/0 with 10.254.{x}.2/30, and a default route to R1.", f"Both PCs reach each other and 192.0.2.{50 + k}, also when one bundle link fails."],
        [C("p", "PC1 reaches PC2", "ping", 2, **{"from": "PC1", "to": f"10.{x}.20.10"}), C("i", "PC2 reaches the address behind R1", "ping", 3, **{"from": "PC2", "to": f"192.0.2.{50 + k}"}), C("f", "PC1 reaches it with one bundle link down", "ping", 2, fail=[["ASW", "g0/1"]], **{"from": "PC1", "to": f"192.0.2.{50 + k}"}), C("e", f"ASW: Po{g} bundles two links with {nm}", "etherchannel", 2, group=g, device="ASW", members=2, proto=pr, layer=2), C("r1", f"DSW is root for VLAN {a}", "stp_root", device="DSW", vlan=a), C("r2", f"DSW is root for VLAN {b}", "stp_root", device="DSW", vlan=b),
         C("n", f"VLAN {a} is named {na} on ASW", "vlan", group="config", device="ASW", vid=a, name=na), C("n2", f"VLAN {b} is named {nb} on DSW", "vlan", group="config", device="DSW", vid=b, name=nb), C("po", f"DSW Po{g} is a trunk for the two VLANs", "iface", group="config", device="DSW", iface=f"po{g}", expect={"mode": "trunk", "allowed": f"{a},{b}"}), C("a3", "ASW G0/3 access, PortFast, BPDU Guard", "iface", group="config", device="ASW", iface="g0/3", expect={"mode": "access", "access_vlan": a, "portfast": True, "bpduguard": True}), C("a4", "ASW G0/4 access, PortFast, BPDU Guard", "iface", group="config", device="ASW", iface="g0/4", expect={"mode": "access", "access_vlan": b, "portfast": True, "bpduguard": True}), C("rp", "DSW G1/0 is a routed port", "iface", group="config", device="DSW", iface="g1/0", expect={"switchport": False, "ip": f"10.254.{x}.2/30"})],
        ref(DSW=f"{vv};int range g0/1 - 2;channel-group {g} mode {m1};int po{g};switchport mode trunk;switchport trunk allowed vlan {a},{b};spanning-tree vlan {a},{b} priority 4096;ip routing;int vlan {a};ip address 10.{x}.10.1 {M24};no shut;int vlan {b};ip address 10.{x}.20.1 {M24};no shut;int g1/0;no switchport;ip address 10.254.{x}.2 {M30};ip route 0.0.0.0 0.0.0.0 10.254.{x}.1", ASW=f"{vv};int range g0/1 - 2;channel-group {g} mode {m2};int po{g};switchport mode trunk;switchport trunk allowed vlan {a},{b};int g0/3;switchport mode access;switchport access vlan {a};int g0/4;switchport mode access;switchport access vlan {b};int range g0/3 - 4;spanning-tree portfast;spanning-tree bpduguard enable") + [["DSW", ["show etherchannel summary", "show spanning-tree"]], ["PC2", [f"ping 192.0.2.{50 + k}"]]],
        [("Verified EtherChannel", ["DSW", "ASW"], r"^(do )?sh\S* ether", "SU"), ("Verified spanning tree or trunks", ["DSW", "ASW"], r"^(do )?sh\S* (span|int\S*.* tr)", None), ("Tested external reachability", ["PC1", "PC2"], r"ping 192\.0\.2\.", PING)],
        [("rp", "Which ASW interface is its root port?", [f"po{g}", f"port-channel{g}", f"port-channel {g}"]), ("gw", "What is PC2's default gateway?", [f"10.{x}.20.1"]), ("flag", "Which flags does the port-channel show on ASW? (two letters)", ["SU"]), ("root", "Which switch is the root bridge?", ["DSW"])],
        "Create the VLANs, bundle the links, trunk the port-channel, set the root, then add SVIs, the routed port and the default route.")

fam("lab-ospf")
for k in range(3):
    b2 = [16, 32, 64][k]
    h = [(100, 50, 25), (60, 25, 12), (120, 60, 28)][k]
    blk = f"10.{b2}.{oct2()}.0/24"
    lans = vlsm(blk, [h[0], h[1], h[2]])
    links = vlsm(blk, [h[0], h[1], h[2], 2, 2])[3:]
    ns = [N(z) for z in lans]
    ls = [N(z) for z in links]
    u = lambda n, i: str(n.network_address + i)
    rb = rg.choice([1000, 10000])
    c = rb // 1000
    t = T({"R1": R(100, 120, "g0/0 g0/2"), "R2": R(340, 120, "g0/0 g0/1 g0/2"), "R3": R(580, 120, "g0/0 g0/2"), "PC1": PC(100, 300, f"{u(ns[0], 5)}/{ns[0].prefixlen}", u(ns[0], 1)), "PC2": PC(340, 300, f"{u(ns[1], 5)}/{ns[1].prefixlen}", u(ns[1], 1)), "PC3": PC(580, 300, f"{u(ns[2], 5)}/{ns[2].prefixlen}", u(ns[2], 1))}, ["R1 g0/0 R2 g0/0", "R2 g0/1 R3 g0/0", "R1 g0/2 PC1 e0", "R2 g0/2 PC2 e0", "R3 g0/2 PC3 e0"])
    base, wild = blk.split("/")[0], "0.0.0.255"
    osp = lambda r: f"router ospf 1;router-id {r}.{r}.{r}.{r};auto-cost reference-bandwidth {rb};passive-interface g0/2;network {base} {wild} area 0"
    lab("sub.vlsm ospf.config ospf.cost ospf.rid", "72-75,166,172-181", f"Address three sites from {blk} by VLSM and connect them with OSPF.", t,
        [f"VLSM, largest first with no gaps: R1 LAN {h[0]} hosts, R2 LAN {h[1]} hosts, R3 LAN {h[2]} hosts, then /30 links R1-R2 and R2-R3 in that order.", "LAN gateways on G0/2 use the first usable address. On each link the first router named uses the first usable address.", "OSPF area 0 everywhere with router IDs 1.1.1.1, 2.2.2.2 and 3.3.3.3. The LANs are passive.", f"The reference bandwidth is {rb} on all routers.", "All PCs reach each other."],
        [C("a", "PC1 reaches PC3", "ping", 3, **{"from": "PC1", "to": u(ns[2], 5)}), C("b", "PC2 reaches PC1", "ping", 2, **{"from": "PC2", "to": u(ns[0], 5)}), C("n1", "R1-R2 FULL", "ospf_nbr", device="R1", peer="R2"), C("n2", "R2-R3 FULL", "ospf_nbr", device="R2", peer="R3"), C("m", f"R1's cost to R3's LAN is {3 * c}", "route", 2, device="R1", prefix=lans[2], code="O", metric=3 * c),
         C("i1", "R1 G0/2 address", "iface", group="config", device="R1", iface="g0/2", expect={"ip": f"{u(ns[0], 1)}/{ns[0].prefixlen}"}), C("i2", "R2 G0/2 address", "iface", group="config", device="R2", iface="g0/2", expect={"ip": f"{u(ns[1], 1)}/{ns[1].prefixlen}"}), C("i3", "R3 G0/2 address", "iface", group="config", device="R3", iface="g0/2", expect={"ip": f"{u(ns[2], 1)}/{ns[2].prefixlen}"}), C("l1", "R2 G0/0 address", "iface", group="config", device="R2", iface="g0/0", expect={"ip": f"{u(ls[0], 2)}/30"}), C("l2", "R3 G0/0 address", "iface", group="config", device="R3", iface="g0/0", expect={"ip": f"{u(ls[1], 2)}/30"}), C("r", "R3 router ID and reference bandwidth", "ospf", group="config", device="R3", rid="3.3.3.3", ref_bw=rb), C("ps", "R1 LAN is passive", "ospf", group="config", device="R1", passive=["g0/2"])],
        ref(R1=f"int g0/2;ip address {u(ns[0], 1)} {ns[0].netmask};no shut;int g0/0;ip address {u(ls[0], 1)} {M30};no shut;" + osp(1), R2=f"int g0/2;ip address {u(ns[1], 1)} {ns[1].netmask};no shut;int g0/0;ip address {u(ls[0], 2)} {M30};no shut;int g0/1;ip address {u(ls[1], 1)} {M30};no shut;" + osp(2), R3=f"int g0/2;ip address {u(ns[2], 1)} {ns[2].netmask};no shut;int g0/0;ip address {u(ls[1], 2)} {M30};no shut;" + osp(3)) + [["R1", ["show ip ospf neighbor", "show ip route"]], ["PC1", [f"ping {u(ns[2], 5)}"]]],
        [("Verified OSPF neighbours", ["R1", "R2", "R3"], r"^(do )?sh\S* ip ospf n", "FULL"), ("Verified the routing table", ["R1", "R2", "R3"], r"^(do )?sh\S* ip ro", None), ("Tested between sites", ["PC1", "PC2", "PC3"], r"(ping|trac\S*) 10\.", None)],
        [("l", "Network and prefix of the R2-R3 link? (a.b.c.d/nn)", [links[1]]), ("bc", "Broadcast address of R2's LAN?", [str(ns[1].broadcast_address)]), ("c", f"OSPF cost of one Gigabit interface in this design?", [str(c)]), ("ad", "Administrative distance of OSPF?", ["110"])],
        f"The LANs are {lans[0]}, {lans[1]} and {lans[2]}, and the links {links[0]} and {links[1]}. Each hop costs {c}, so R1 reaches R3's LAN with {3 * c}.")

fam("lab-edge")
for k in range(3):
    a, b = vl(2)
    x, g = oct2(), rg.randrange(1, 100)
    h2 = g + 100
    ver = 1 + k % 2
    v2 = "standby version 2;" if ver == 2 else ""
    n = 220 + k
    t = T({"R1": R(180, 40, "g0/0 g0/1"), "R2": R(480, 40, "g0/0 g0/1"), "CORE": R(330, -110, "g0/0 g0/1", f"int g0/0;ip address 10.{n}.0.1 {M30};no shut;int g0/1;ip address 10.{n}.0.5 {M30};no shut;int lo0;ip address 172.31.{x}.1 255.255.255.255;router ospf 1;router-id 9.9.9.{k + 1};network 10.{n}.0.0 0.0.0.7 area 0;network 172.31.{x}.1 0.0.0.0 area 0"), "SW1": SW(330, 180, "g0/1 g0/2 g0/3 g0/4"), "PC1": PC(230, 320, f"10.{x}.10.10/24", f"10.{x}.10.1"), "PC2": PC(430, 320, f"10.{x}.20.10/24", f"10.{x}.20.1")}, ["R1 g0/0 SW1 g0/1", "R2 g0/0 SW1 g0/2", "R1 g0/1 CORE g0/0", "R2 g0/1 CORE g0/1", "SW1 g0/3 PC1 e0", "SW1 g0/4 PC2 e0"])
    sub = lambda o, act10: f"int g0/0;no shut;int g0/0.{a};encapsulation dot1q {a};ip address 10.{x}.10.{o} {M24};{v2}standby {g} ip 10.{x}.10.1" + (f";standby {g} priority 120;standby {g} preempt" if act10 else "") + f";int g0/0.{b};encapsulation dot1q {b};ip address 10.{x}.20.{o} {M24};{v2}standby {h2} ip 10.{x}.20.1" + ("" if act10 else f";standby {h2} priority 120;standby {h2} preempt")
    osp = lambda l: f"int g0/1;ip address 10.{n}.0.{l} {M30};no shut;router ospf 1;network 10.{n}.0.0 0.0.0.7 area 0;network 10.{x}.0.0 0.0.255.255 area 0;passive-interface g0/0.{a};passive-interface g0/0.{b}"
    lab("fhrp.hsrp ivr.roas ospf.config fhrp.concepts", "93-97,172-181,190-196", "Redundant edge with router-on-a-stick, HSRP load sharing and OSPF. CORE is complete.", t,
        [f"SW1: VLANs {a} and {b}, trunks on G0/1-2, access ports G0/3 (VLAN {a}) and G0/4 (VLAN {b}).", f"Sub-interfaces .{a} (10.{x}.10.0/24) and .{b} (10.{x}.20.0/24): R1 uses host address .2 and R2 uses .3.", f"HSRP version {ver}: group {g} = 10.{x}.10.1 active on R1, group {h2} = 10.{x}.20.1 active on R2. The active router has priority 120 and preempts.", f"R1 G0/1 is 10.{n}.0.2/30 and R2 G0/1 is 10.{n}.0.6/30.", "OSPF area 0 on the core links and the VLAN subnets. The sub-interfaces are passive.", f"Both PCs reach 172.31.{x}.1, also when one router fails."],
        [C("p1", "PC1 reaches CORE's loopback", "ping", 2, **{"from": "PC1", "to": f"172.31.{x}.1"}), C("p2", "PC2 reaches CORE's loopback", "ping", 2, **{"from": "PC2", "to": f"172.31.{x}.1"}), C("f1", "PC1 survives the loss of R1", "ping", 3, fail=[["R1", "g0/0"], ["R1", "g0/1"]], **{"from": "PC1", "to": f"172.31.{x}.1"}), C("f2", "PC2 survives the loss of R2", "ping", 2, fail=[["R2", "g0/0"], ["R2", "g0/1"]], **{"from": "PC2", "to": f"172.31.{x}.1"}), C("v", "PC2's traffic uses R2", "path", via="R2", **{"from": "PC2", "to": f"172.31.{x}.1"}), C("iv", "PC1 reaches PC2", "ping", **{"from": "PC1", "to": f"10.{x}.20.10"}),
         C("h1", f"R1 active in group {g}", "hsrp", group=g, device="R1", iface=f"g0/0.{a}", vip=f"10.{x}.10.1", state="Active", preempt=True, version=ver), C("h2", f"R2 active in group {h2}", "hsrp", group=h2, device="R2", iface=f"g0/0.{b}", vip=f"10.{x}.20.1", state="Active", preempt=True, version=ver), C("pa", "R1's sub-interfaces are passive", "ospf", group="config", device="R1", passive=[f"g0/0.{a}", f"g0/0.{b}"]), C("pb", "R2's sub-interfaces are passive", "ospf", group="config", device="R2", passive=[f"g0/0.{a}", f"g0/0.{b}"]), C("tr", "SW1 G0/2 is a manual trunk", "iface", group="config", device="SW1", iface="g0/2", expect={"mode": "trunk"}), C("ac", f"SW1 G0/4 is an access port in VLAN {b}", "iface", group="config", device="SW1", iface="g0/4", expect={"mode": "access", "access_vlan": b})],
        ref(SW1=f"vlan {a},{b};int range g0/1 - 2;switchport mode trunk;int g0/3;switchport mode access;switchport access vlan {a};int g0/4;switchport mode access;switchport access vlan {b}", R1=sub(2, True) + ";" + osp(2), R2=sub(3, False) + ";" + osp(6)) + [["R1", ["show standby brief", "show ip ospf neighbor"]], ["PC1", [f"ping 172.31.{x}.1"]]],
        [("Verified HSRP roles", ["R1", "R2"], r"^(do )?sh\S* stand", "Active"), ("Verified OSPF", ["R1", "R2"], r"^(do )?sh\S* ip (ospf|ro)", None), ("Tested from a PC", ["PC1", "PC2"], r"(ping|trac\S*) 172\.31\.", None)],
        [("mac", f"Virtual MAC address of group {g}? (xxxx.xxxx.xxxx)", [f"0000.0c9f.f{g:03x}" if ver == 2 else f"0000.0c07.ac{g:02x}"]), ("act", f"Which router is active for VLAN {b}?", ["R2"]), ("rid", "What is CORE's OSPF router ID?", [f"9.9.9.{k + 1}"]), ("mc", f"Which multicast address does HSRP version {ver} use?", ["224.0.0.102" if ver == 2 else "224.0.0.2"])],
        "Each VLAN has its own HSRP group, so the load is shared. OSPF gives CORE a path to both VLANs through either router.")
