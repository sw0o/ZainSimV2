"""Read-only output: running-config and show commands."""
from __future__ import annotations

import ipaddress
from collections import OrderedDict

from .engine import Network
from .model import Device, Interface, fmt_vlans, if_num, if_type, plen_to_mask, short

BANNER = "ZainSim simulated IOS-style CLI (training simulator, not Cisco IOS)"


def if_config(d: Device, f: Interface) -> list[str]:
    o = [f"interface {f.name}"]
    a = o.append
    if f.description:
        a(f" description {f.description}")
    if f.dot1q:
        a(f" encapsulation dot1Q {f.dot1q}" + (" native" if f.dot1q_native else ""))
    if d.is_switch and not f.switchport and (f.is_phys or f.type == "Port-channel"):
        a(" no switchport")
    if f.switchport:
        if f.access_vlan != 1:
            a(f" switchport access vlan {f.access_vlan}")
        if f.encap != "negotiate":
            a(f" switchport trunk encapsulation {f.encap}")
        if f.native != 1:
            a(f" switchport trunk native vlan {f.native}")
        if f.allowed is not None:
            a(f" switchport trunk allowed vlan {fmt_vlans(f.allowed)}")
        if f.mode != "dynamic auto":
            a(f" switchport mode {f.mode}")
        if f.nonegotiate:
            a(" switchport nonegotiate")
    if f.is_phys and f.type == "Serial" and f.wan_encap != "hdlc":
        a(f" encapsulation {f.wan_encap}")
    if f.bandwidth:
        a(f" bandwidth {f.bandwidth}")
    if f.mtu != 1500:
        a(f" ip mtu {f.mtu}")
    if f.ip:
        a(f" ip address {f.ip} {plen_to_mask(f.plen)}")
    elif not f.switchport:
        a(" no ip address")
    if f.hsrp and f.hsrp_version != 1:
        a(f" standby version {f.hsrp_version}")
    for g, h in sorted(f.hsrp.items()):
        if h.vip:
            a(f" standby {g} ip {h.vip}")
        if h.priority != 100:
            a(f" standby {g} priority {h.priority}")
        if h.preempt:
            a(f" standby {g} preempt")
    if f.ospf_net:
        a(f" ip ospf network {f.ospf_net.lower().replace('_', '-')}")
    if f.ospf_hello:
        a(f" ip ospf hello-interval {f.ospf_hello}")
    if f.ospf_dead:
        a(f" ip ospf dead-interval {f.ospf_dead}")
    if f.ospf_priority != 1:
        a(f" ip ospf priority {f.ospf_priority}")
    if f.ospf_cost:
        a(f" ip ospf cost {f.ospf_cost}")
    if f.ospf_area:
        a(f" ip ospf {f.ospf_area[0]} area {f.ospf_area[1]}")
    if f.duplex != "auto":
        a(f" duplex {f.duplex}")
    if f.speed != "auto":
        a(f" speed {f.speed}")
    if f.clock_rate:
        a(f" clock rate {f.clock_rate}")
    if f.channel_protocol:
        a(f" channel-protocol {f.channel_protocol}")
    if f.channel:
        a(f" channel-group {f.channel[0]} mode {f.channel[1]}")
    for v, c in sorted(f.stp_cost.items()):
        a(f" spanning-tree {'vlan %d ' % v if v else ''}cost {c}")
    for v, c in sorted(f.stp_prio.items()):
        a(f" spanning-tree {'vlan %d ' % v if v else ''}port-priority {c}")
    if f.portfast:
        a(" spanning-tree portfast")
    if f.bpduguard:
        a(" spanning-tree bpduguard enable")
    if f.shutdown:
        a(" shutdown")
    elif f.type == "Vlan" or (d.kind == "router" and f.is_phys):
        a(" no shutdown")
    return o


def running_config(d: Device) -> str:
    o: list[str] = [f"hostname {d.hostname}"]
    if d.pw_encrypt:
        o.append("service password-encryption")
    if d.enable_secret:
        o.append(f"enable secret 5 $zs${d.enable_secret}")
    if d.enable_password:
        o.append("enable password " + ("7 08" + d.enable_password.encode().hex().upper() if d.pw_encrypt else d.enable_password))
    if d.is_switch:
        if d.ip_routing:
            o.append("ip routing")
        o.append(f"spanning-tree mode {d.stp_mode}")
        if d.portfast_default:
            o.append("spanning-tree portfast default")
        if d.bpduguard_default:
            o.append("spanning-tree portfast bpduguard default")
        for v, p in sorted(d.stp_prio.items()):
            o.append(f"spanning-tree vlan {v} priority {p}")
        for v in sorted(d.stp_disabled):
            o.append(f"no spanning-tree vlan {v}")
        for word, table in (("hello-time", d.stp_hello), ("forward-time", d.stp_fwd), ("max-age", d.stp_maxage)):
            for v, t in sorted(table.items()):
                o.append(f"spanning-tree vlan {v} {word} {t}")
        if d.ec_lb != "src-mac":
            o.append(f"port-channel load-balance {d.ec_lb}")
        for v in sorted(d.vlans.values(), key=lambda v: v.id):
            if v.id != 1:
                o.append(f"vlan {v.id}")
                if v.name != f"VLAN{v.id:04d}":
                    o.append(f" name {v.name}")
                if v.shutdown:
                    o.append(" shutdown")
    for f in d.sorted_ifs():
        o += ["!"] + if_config(d, f)
    for p in d.ospf.values():
        o += ["!", f"router ospf {p.pid}"]
        if p.router_id:
            o.append(f" router-id {p.router_id}")
        if p.ref_bw != 100:
            o.append(f" auto-cost reference-bandwidth {p.ref_bw}")
        if p.passive_default:
            o.append(" passive-interface default")
            o += [f" no passive-interface {i}" for i in sorted(p.active_ifs)]
        else:
            o += [f" passive-interface {i}" for i in sorted(p.passive)]
        o += [f" network {a} {w} area {ar}" for a, w, ar in p.networks]
        if p.default_originate:
            o.append(" default-information originate" + (" always" if p.default_originate == "always" else ""))
        if p.distance != 110:
            o.append(f" distance {p.distance}")
        if p.max_paths != 4:
            o.append(f" maximum-paths {p.max_paths}")
        if p.shutdown:
            o.append(" shutdown")
    for s in d.simple:
        o += ["!", f"router {s.kind}" + (f" {s.asn}" if s.kind == "eigrp" else "")] + [" " + x for x in s.lines]
    o.append("!")
    if d.default_gateway and d.is_switch:
        o.append(f"ip default-gateway {d.default_gateway}")
    for s in d.static:
        o.append(f"ip route {s.net.network_address} {s.net.netmask}" + (f" {s.exit_if}" if s.exit_if else "")
                 + (f" {s.next_hop}" if s.next_hop else "") + (f" {s.ad}" if s.ad != 1 else ""))
    if d.banner:
        o.append(f"banner motd #{d.banner}#")
    o += ["line con 0"] + [" " + x for x in d.console] + ["line vty 0 4"] + [" " + x for x in d.vty] + ["end"]
    return "\n".join(o)


def ip_int_brief(d: Device) -> str:
    o = [f"{'Interface':<23}{'IP-Address':<16}{'OK?':<4}{'Method':<7}{'Status':<22}Protocol"]
    for f in d.sorted_ifs():
        o.append(f"{f.name:<23}{f.ip or 'unassigned':<16}{'YES':<4}{'manual' if f.ip else 'unset':<7}"
                 f"{f.status:<22}{'up' if f.proto else 'down'}")
    return "\n".join(o)


def int_status(net: Network, d: Device) -> str:
    o = [f"{'Port':<10}{'Name':<19}{'Status':<13}{'Vlan':<11}{'Duplex':>6} {'Speed':>6} Type"]
    for f in d.sorted_ifs():
        if not (f.is_phys or f.type == "Port-channel"):
            continue
        st = "err-disabled" if f.err_disabled else "disabled" if f.shutdown else "connected" if f.link else "notconnect"
        vl = "routed" if not f.switchport else "trunk" if f.oper_mode == "trunk" else str(f.access_vlan)
        o.append(f"{short(f.name):<10}{f.description[:18]:<19}{st:<13}{vl:<11}"
                 f"{('a-full' if f.link and f.duplex == 'auto' else f.duplex):>6} "
                 f"{('a-' + str(int(f.bw_kbps // 1000)) if f.link and f.speed == 'auto' else f.speed):>6} 10/100/1000BaseTX")
    return "\n".join(o)


def vlan_brief(d: Device) -> str:
    o = [f"{'VLAN':<5}{'Name':<33}{'Status':<10}Ports", f"{'-' * 4} {'-' * 32} {'-' * 9} {'-' * 31}"]
    for v in sorted(d.vlans.values(), key=lambda v: v.id):
        ports = [short(f.name) for f in d.sorted_ifs()
                 if f.switchport and f.oper_mode != "trunk" and not f.bundle == "P" and f.access_vlan == v.id]
        lines = [", ".join(ports[i:i + 4]) for i in range(0, len(ports), 4)] or [""]
        o.append(f"{v.id:<5}{v.name:<33}{'act/lshut' if v.shutdown else 'active':<10}{lines[0]}")
        o += [" " * 48 + x for x in lines[1:]]
    for i, n in ((1002, "fddi-default"), (1003, "token-ring-default"), (1004, "fddinet-default"), (1005, "trnet-default")):
        o.append(f"{i:<5}{n:<33}act/unsup")
    return "\n".join(o)


def int_trunk(net: Network, d: Device) -> str:
    tr = [f for f in d.sorted_ifs() if f.oper_mode == "trunk" and f.proto and f.bundle != "P"]
    if not tr:
        return ""
    o = [f"{'Port':<12}{'Mode':<13}{'Encapsulation':<15}{'Status':<14}Native vlan"]
    md = {"trunk": "on", "dynamic desirable": "desirable", "dynamic auto": "auto"}
    for f in tr:
        o.append(f"{short(f.name):<12}{md[f.mode]:<13}{'802.1q' if f.encap == 'dot1q' or not d.needs_encap else 'n-802.1q':<15}{'trunking':<14}{f.native}")
    o += ["", f"{'Port':<12}Vlans allowed on trunk"]
    o += [f"{short(f.name):<12}{fmt_vlans(f.allowed) if f.allowed is not None else '1-4094'}" for f in tr]
    o += ["", f"{'Port':<12}Vlans allowed and active in management domain"]
    o += [f"{short(f.name):<12}{fmt_vlans(v for v in d.vlans if f.allows(v))}" for f in tr]
    o += ["", f"{'Port':<12}Vlans in spanning tree forwarding state and not pruned"]
    o += [f"{short(f.name):<12}{fmt_vlans(v for v in d.vlans if f.allows(v) and net._forwarding(d.name, f, v))}" for f in tr]
    return "\n".join(o)


def int_switchport(d: Device, f: Interface) -> str:
    vn = lambda v: f"{v} ({d.vlans[v].name if v in d.vlans else 'Inactive'})"
    return "\n".join([
        f"Name: {short(f.name)}", f"Switchport: {'Enabled' if f.switchport else 'Disabled'}",
        "Administrative Mode: " + {"access": "static access"}.get(f.mode, f.mode),
        "Operational Mode: " + {"access": "static access", "routed": "routed"}.get(f.oper_mode, f.oper_mode),
        f"Administrative Trunking Encapsulation: {f.encap}",
        f"Negotiation of Trunking: {'Off' if f.nonegotiate or f.mode == 'access' else 'On'}",
        f"Access Mode VLAN: {vn(f.access_vlan)}", f"Trunking Native Mode VLAN: {vn(f.native)}",
        f"Trunking VLANs Enabled: {'ALL' if f.allowed is None else fmt_vlans(f.allowed)}"])


def interfaces(d: Device, f: Interface) -> str:
    proto = "up" if f.proto else "down"
    if f.err_disabled:
        proto = f"down (err-disabled)"
    elif not f.link and f.switchport and not f.shutdown:
        proto = "down (notconnect)"
    o = [f"{f.name} is {f.status}, line protocol is {proto}",
         f"  Hardware is simulated, address is {f.mac} (bia {f.mac})"]
    if f.description:
        o.append(f"  Description: {f.description}")
    if f.ip:
        o.append(f"  Internet address is {f.ip}/{f.plen}")
    o.append(f"  MTU 1500 bytes, BW {f.bw_kbps} Kbit/sec")
    if f.dot1q:
        o.append(f"  Encapsulation 802.1Q Virtual LAN, Vlan ID  {f.dot1q}.")
    elif f.type == "Serial":
        o.append(f"  Encapsulation {f.wan_encap.upper()}")
    if f.is_phys and f.type != "Serial":
        o.append(f"  {f.duplex.capitalize()}-duplex, {f.speed + 'Mb/s' if f.speed.isdigit() else 'Auto-speed'}")
        o.append("     0 runts, 0 giants, 0 throttles\n     0 input errors, 0 CRC, 0 frame, 0 overrun, 0 ignored\n     0 output errors, 0 collisions, 0 interface resets")
    return "\n".join(o)


def ip_route(net: Network, d: Device, only: str | None = None) -> str:
    if d.kind != "router" and not d.ip_routing:
        return f"Default gateway is {d.default_gateway or 'not set'}\n\nHost               Gateway           Last Use    Total Uses  Interface"
    rib = net.rib[d.name]
    z = [r for r in rib if r.net.prefixlen == 0]
    o = ["Codes: L - local, C - connected, S - static, R - RIP, D - EIGRP, O - OSPF",
         "       IA - OSPF inter area, E1 - OSPF external type 1, E2 - OSPF external type 2",
         "       * - candidate default", ""]
    if z:
        h = z[0].hops[0]
        o.append(f"Gateway of last resort is {h[0] or '0.0.0.0'} to network 0.0.0.0")
    else:
        o.append("Gateway of last resort is not set")
    o.append("")
    classes = OrderedDict()

    def classful(n):
        a = int(n.network_address) >> 24
        p = 8 if a < 128 else 16 if a < 192 else 24
        if n.prefixlen < p:
            return n
        return n.supernet(new_prefix=p)
    for r in sorted(rib, key=lambda r: (int(r.net.network_address), r.net.prefixlen)):
        if only and not (r.code.startswith(only) or (only == "C" and r.code == "C")):
            continue
        classes.setdefault(classful(r.net), []).append(r)
    for c, rs in classes.items():
        if len(rs) > 1 or rs[0].net != c:
            ms = {r.net.prefixlen for r in rs}
            o.append(f"      {c} is variably subnetted, {len({r.net for r in rs})} subnets, {len(ms)} masks" if len(ms) > 1
                     else f"      {c.network_address}/{ms.pop()} is subnetted, {len({r.net for r in rs})} subnets")
        for r in rs:
            code = r.code
            if r.code in ("S", "R", "D") and r.net.prefixlen == 0:
                code = r.code + "*"
            head = f"{code:<9}{str(r.net)}"
            for i, (nh, ifn) in enumerate(r.hops):
                if nh is None:
                    tail = f" is directly connected, {ifn}"
                else:
                    dyn = r.code[0] in "ORD"
                    age = ", 00:04:17" if r.code.startswith("O") else f", {route_age(net, r)}" if dyn else ""
                    tail = f" [{r.ad}/{r.metric}] via {nh}{age}" + \
                           (f", {ifn}" if dyn or any(s.exit_if and s.next_hop == nh for s in d.static) else "")
                o.append((head if i == 0 else " " * len(head)) + tail)
    return "\n".join(o)


def ip_route_lookup(net: Network, d: Device, ip: str) -> str:
    r = net.lookup(d.name, ip)
    if not r:
        return "% Network not in table"
    nm = {"C": "connected", "L": "connected", "S": "static", "R": "rip"}.get(r.code[0], "ospf")
    if r.code == "D":
        nm = f"eigrp {net.eigrp[d.name]['proc'].asn}"
    o = [f"Routing entry for {r.net}", f'  Known via "{nm}", distance {r.ad}, metric {r.metric}', "  Routing Descriptor Blocks:"]
    for nh, ifn in r.hops:
        o.append(f"  * {nh}, via {ifn}" if nh else f"  * directly connected, via {ifn}")
    return "\n".join(o)


def arp(net: Network, d: Device) -> str:
    o = [f"{'Protocol':<10}{'Address':<17}{'Age (min)':<11}{'Hardware Addr':<16}{'Type':<7}Interface"]
    rows = {}
    for f in d.sorted_ifs():
        if f.ip and f.proto and f.type not in ("Loopback", "Serial"):
            rows[f.ip] = ("-", f.mac, f.name)
    for ip, (mac, ifn) in d.arp.items():
        if d.interfaces[ifn].proto:
            rows.setdefault(ip, ("0", mac, ifn))
    for ip in sorted(rows, key=ipaddress.ip_address):
        age, mac, ifn = rows[ip]
        o.append(f"{'Internet':<10}{ip:<17}{age:>9}  {mac:<16}{'ARPA':<7}{ifn}")
    return "\n".join(o)


def mac_table(d: Device) -> str:
    o = ["          Mac Address Table", "-" * 43, "", f"{'Vlan':<8}{'Mac Address':<18}{'Type':<12}Ports", f"{'-' * 4}    {'-' * 11}       {'-' * 8}    {'-' * 5}"]
    for (v, mac), p in sorted(d.mac_table.items()):
        if d.interfaces[p].proto:
            o.append(f"{v:>4}    {mac:<18}{'DYNAMIC':<12}{short(p)}")
    o.append(f"Total Mac Addresses for this criterion: {sum(1 for p in d.mac_table.values() if d.interfaces[p].proto)}")
    return "\n".join(o)


def spanning_tree(net: Network, d: Device, vlan: int | None = None) -> str:
    out = []
    for v, s in sorted(net.stp.get(d.name, {}).items()):
        if vlan and v != vlan:
            continue
        if not s.ports:
            continue
        o = [f"VLAN{v:04d}", f"  Spanning tree enabled protocol {'rstp' if d.stp_mode == 'rapid-pvst' else 'ieee'}",
             f"  Root ID    Priority    {s.root_prio}", f"             Address     {s.root_mac}"]
        if s.root_dev == d.name:
            o.append("             This bridge is the root")
        else:
            p = s.ports[s.root_port]
            o += [f"             Cost        {s.root_cost}", f"             Port        {p.port_id[1]} ({s.root_port})"]
        h, ma, fd = s.timers
        o += [f"             Hello Time  {h:>2} sec  Max Age {ma} sec  Forward Delay {fd} sec", "",
              f"  Bridge ID  Priority    {s.bid[0]}  (priority {s.bid[0] - v} sys-id-ext {v})",
              f"             Address     {s.bid[1]}", "",
              f"{'Interface':<20}{'Role':<5}{'Sts':<4}{'Cost':<10}{'Prio.Nbr':<9}Type",
              f"{'-' * 19} {'-' * 4} {'-' * 3} {'-' * 9} {'-' * 8} {'-' * 32}"]
        for n in sorted(s.ports, key=lambda n: s.ports[n].port_id[1]):
            p, f = s.ports[n], d.interfaces[n]
            typ = "P2p" + (" Edge" if net.eff_portfast(d, f) and f.oper_mode == "access" else "") + (" *PVID_Inc" if p.state == "BKN" else "")
            o.append(f"{short(n):<20}{p.role:<5}{p.state + ('*' if p.state == 'BKN' else ''):<4}{p.cost:<10}{p.port_id[0]}.{p.port_id[1]:<5}{typ}")
        out.append("\n".join(o))
    return "\n\n".join(out) or ("Spanning tree instance(s) for vlan %s does not exist." % vlan if vlan else "No spanning tree instances exist.")


def etherchannel_summary(net: Network, d: Device) -> str:
    pos = [f for f in d.sorted_ifs() if f.type == "Port-channel"]
    o = ["Flags:  D - down        P - bundled in port-channel", "        I - stand-alone s - suspended",
         "        R - Layer3      S - Layer2", "        U - in use", "",
         f"Number of channel-groups in use: {len(pos)}", f"Number of aggregators:           {len(pos)}", "",
         "Group  Port-channel  Protocol    Ports", "------+-------------+-----------+-----------------------------------------------"]
    pr = {"active": "LACP", "passive": "LACP", "desirable": "PAgP", "auto": "PAgP", "on": "-"}
    for f in pos:
        ms = net.members(d, f)
        proto = pr[ms[0].channel[1]] if ms else "-"
        fl = ("S" if f.switchport else "R") + ("U" if f.proto else "D")
        o.append(f"{if_num(f.name):<7}{short(f.name) + '(' + fl + ')':<14}{proto:>7}      " + " ".join(f"{short(m.name)}({m.bundle or 'D'})" for m in ms))
    return "\n".join(o)


def standby(net: Network, d: Device, brief: bool) -> str:
    o = [f"{'':21}P indicates configured to preempt.", f"{'':21}|", f"{'Interface':<12}{'Grp':<5}{'Pri':<4}P {'State':<9}{'Active':<16}{'Standby':<16}Virtual IP"] if brief else []
    for f in d.sorted_ifs():
        for g, h in sorted(f.hsrp.items()):
            k = (d.name, f.name, g)
            st = net.hsrp_state.get(k, "Init")
            act, sb = net.hsrp_peer.get(k, (None, None))
            me = lambda m: "unknown" if not m else "local" if (m[2], m[3]) == (d.name, f.name) else str(m[1])
            if brief:
                o.append(f"{short(f.name):<12}{g:<5}{h.priority:<4}{'P' if h.preempt else ' '} {st:<9}{me(act):<16}{me(sb):<16}{h.vip or 'unknown'}")
            else:
                o += [f"{f.name} - Group {g}" + (f" (version 2)" if f.hsrp_version == 2 else ""), f"  State is {st}",
                      f"  Virtual IP address is {h.vip}", f"  Active virtual MAC address is {net.hsrp_mac(f.hsrp_version, g)}",
                      "  Hello time 3 sec, hold time 10 sec", f"  Preemption {'enabled' if h.preempt else 'disabled'}",
                      f"  Active router is {me(act)}", f"  Standby router is {me(sb)}", f"  Priority {h.priority}" + (" (default 100)" if h.priority == 100 else f" (configured {h.priority})")]
    return "\n".join(o)


def ospf_neighbor(net: Network, d: Device) -> str:
    ns = net.ospf_nbrs.get(d.name, [])
    if not ns:
        return ""
    o = ["", f"{'Neighbor ID':<16}{'Pri':<6}{'State':<16}{'Dead Time':<12}{'Address':<16}Interface"]
    for n in sorted(ns, key=lambda n: (n.local_if, n.rid)):
        h, dead = net.ospf_timers(d.interfaces[n.local_if])
        left = dead - (net.now - n.lost) if n.lost is not None else dead - (int(net.now) + 3) % h  # hellos are not aligned with the clock
        o.append(f"{n.rid:<16}{n.priority:>3}   {n.state + '/' + ('  -' if n.role == '-' else n.role):<16}{hms(left):<12}{n.ip:<16}{n.local_if}")
    return "\n".join(o)


def ospf_interface(net: Network, d: Device, brief: bool, only: str | None = None) -> str:
    o = [f"{'Interface':<13}{'PID':<6}{'Area':<16}{'IP Address/Mask':<20}{'Cost':<6}{'State':<6}Nbrs F/C"] if brief else []
    for ifn, (p, area) in net.ospf_en.get(d.name, {}).items():
        if only and ifn != only:
            continue
        f = d.interfaces[ifn]
        ns = [n for n in net.ospf_nbrs[d.name] if n.local_if == ifn]
        full = sum(n.state == "FULL" for n in ns)
        t = net.ospf_net(f)
        st = {"LOOPBACK": "LOOP", "POINT_TO_POINT": "P2P"}.get(t) or {"DR": "DR", "BDR": "BDR", "DROTHER": "DROTH"}[net.dr_role.get((d.name, ifn), "DROTHER")]
        h, dd = net.ospf_timers(f)
        if brief:
            o.append(f"{short(ifn):<13}{p.pid:<6}{area:<16}{f.ip + '/' + str(f.plen):<20}{net.ospf_cost(p, f):<6}{st:<6}{full}/{len(ns)}")
        else:
            o += [f"{ifn} is up, line protocol is up", f"  Internet Address {f.ip}/{f.plen}, Area {area}",
                  f"  Process ID {p.pid}, Router ID {p.active_rid}, Network Type {t}, Cost: {net.ospf_cost(p, f)}",
                  f"  Transmit Delay is 1 sec, State {st}, Priority {f.ospf_priority}",
                  f"  Timer intervals configured, Hello {h}, Dead {dd}, Wait {dd}, Retransmit 5"]
            if p.is_passive(ifn):
                o.append("    No Hellos (Passive interface)")
            o.append(f"  Neighbor Count is {len(ns)}, Adjacent neighbor count is {full}")
    return "\n".join(o)


def ip_protocols(net: Network, d: Device) -> str:
    o = []
    for p in d.ospf.values():
        o += [f'Routing Protocol is "ospf {p.pid}"', f"  Router ID {p.active_rid or '0.0.0.0'}",
              "  Number of areas in this router is 1. 1 normal 0 stub 0 nssa", f"  Maximum path: {p.max_paths}", "  Routing for Networks:"]
        o += [f"    {a} {w} area {ar}" for a, w, ar in p.networks]
        ex = [f for f in d.sorted_ifs() if f.ospf_area and f.ospf_area[0] == p.pid]
        if ex:
            o.append(f"  Routing on Interfaces Configured Explicitly (Area {ex[0].ospf_area[1]}):")
            o += [f"    {f.name}" for f in ex]
        pas = [f.name for f in d.sorted_ifs() if p.is_passive(f.name)]
        if pas:
            o += ["  Passive Interface(s):"] + [f"    {x}" for x in pas]
        o += [f"  Distance: (default is 110)" if p.distance == 110 else f"  Distance: {p.distance} (default is 110)", ""]
    for s in d.simple:
        o += rip_protocols(net, d) if s.kind == "rip" else eigrp_protocols(net, d, s)
    return "\n".join(o)


def hms(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def route_age(net: Network, r) -> str:
    if r.code.startswith("R"):
        return hms(int(net.now) % 30)  # time since the last periodic update
    return hms(net.now - (r.since if r.since is not None else net.now))


def _nets_and_passive(info) -> list[str]:
    p = info["proc"]
    o = ["  Routing for Networks:"]
    for x in p.networks:
        w = x.split()
        o.append(f"    {w[0]}" if len(w) == 1 or p.kind == "rip" else f"    {w[0]} {w[1]}")
    pas = sorted(p.passive & set(p.enabled)) if p.passive else []
    if pas:
        o += ["  Passive Interface(s):"] + [f"    {x}" for x in pas]
    o += ["  Routing Information Sources:", f"    {'Gateway':<16}{'Distance':<14}Last Update"]
    for n in info["nbrs"]:
        last = int(net_now(info) - n["lost"]) if n["lost"] is not None else int(net_now(info)) % (30 if p.kind == "rip" else 5)
        o.append(f"    {n['ip']:<16}{p.distance:<14}{hms(last)}")
    return o


def net_now(info):
    return info["now"]


def rip_protocols(net: Network, d: Device) -> list[str]:
    info = net.rip.get(d.name)
    if not info:
        return ['Routing Protocol is "rip"', "  (inactive: no interface matches a network statement, or IP routing is off)", ""]
    info["now"] = net.now
    p = info["proc"]
    send, recv = (str(p.version), str(p.version)) if p.version else ("1", "1 2")
    o = ['Routing Protocol is "rip"', "  Outgoing update filter list for all interfaces is not set",
         "  Incoming update filter list for all interfaces is not set",
         f"  Sending updates every 30 seconds, next due in {30 - int(net.now) % 30} seconds",
         "  Invalid after 180 seconds, hold down 180, flushed after 240", "  Redistributing: rip",
         f"  Default version control: send version {send}, receive " + ("any version" if not p.version else f"version {recv}"),
         f"    {'Interface':<22}{'Send':<6}{'Recv':<6}Triggered RIP  Key-chain"]
    for ifn in sorted(p.enabled):
        if ifn not in p.passive:
            o.append(f"    {ifn:<22}{send:<6}{recv:<6}")
    o += [f"  Automatic network summarization is {'in effect' if p.autosum else 'not in effect'}", f"  Maximum path: {p.max_paths}"]
    o += _nets_and_passive(info)
    o += [f"  Distance: (default is 120)" if p.distance == 120 else f"  Distance: {p.distance} (default is 120)", ""]
    return o


def eigrp_protocols(net: Network, d: Device, s) -> list[str]:
    info = net.eigrp.get(d.name)
    if not info or info["proc"].asn != s.asn:
        return [f'Routing Protocol is "eigrp {s.asn}"', "  (inactive: no interface matches a network statement, or IP routing is off)", ""]
    info["now"] = net.now
    p = info["proc"]
    o = [f'Routing Protocol is "eigrp {p.asn}"', "  Outgoing update filter list for all interfaces is not set",
         "  Incoming update filter list for all interfaces is not set", "  Default networks flagged in outgoing updates",
         "  Default networks accepted from incoming updates", f"  EIGRP-IPv4 Protocol for AS({p.asn})",
         "    Metric weight K1=1, K2=0, K3=1, K4=0, K5=0", f"    Router-ID: {p.rid}", "    Topology : 0 (base)",
         "      Active Timer: 3 min", f"      Distance: internal {p.distance} external 170", f"      Maximum path: {p.max_paths}",
         "      Maximum hopcount 100", f"      Maximum metric variance {p.variance}", "",
         f"  Automatic Summarization: {'enabled' if p.autosum else 'disabled'}", f"  Maximum path: {p.max_paths}"]
    o += _nets_and_passive(info)
    o += [f"  Distance: internal {p.distance} external 170", ""]
    return o


def eigrp_neighbors(net: Network, d: Device) -> str:
    info = net.eigrp.get(d.name)
    if not info:
        return ""
    o = [f"EIGRP-IPv4 Neighbors for AS({info['proc'].asn})",
         f"{'H':<4}{'Address':<24}{'Interface':<23}{'Hold':>4} {'Uptime':<9}{'SRTT':>5}{'RTO':>6}  Q  Seq",
         f"{'':<51}{'(sec)':>5}{'':<10}(ms){'':<7}Cnt Num"]
    for h, n in enumerate(info["nbrs"]):
        hold = 15 - (net.now - n["lost"]) if n["lost"] is not None else 15 - int(net.now) % 5
        o.append(f"{h:<4}{n['ip']:<24}{short(n['if']):<23}{int(hold):>4} {hms(net.now - n['since']):<9}{1:>5}{100:>6}  0  {5 + h}")
    return "\n".join(o)


def eigrp_topology(net: Network, d: Device, all_links: bool = False) -> str:
    info = net.eigrp.get(d.name)
    if not info:
        return ""
    p = info["proc"]
    o = [f"EIGRP-IPv4 Topology Table for AS({p.asn})/ID({p.rid})",
         "Codes: P - Passive, A - Active, U - Update, Q - Query, R - Reply,",
         "       r - reply Status, s - sia Status", ""]
    for n in sorted(info["topo"], key=lambda n: (int(n.network_address), n.prefixlen)):
        t = info["topo"][n]
        o.append(f"P {n}, {len(t['succ'])} successors, FD is {t['fd']}")
        if t["connected"]:
            o.append(f"        via Connected, {t['succ'][0].lif}")
            continue
        from .dv import composite
        for e in t["succ"] + t["fs"]:
            o.append(f"        via {e.nh} ({composite(e.metric)}/{e.rd}), {e.lif}")
    return "\n".join(o)


def eigrp_interfaces(net: Network, d: Device) -> str:
    info = net.eigrp.get(d.name)
    if not info:
        return ""
    p = info["proc"]
    o = [f"EIGRP-IPv4 Interfaces for AS({p.asn})", f"{'Interface':<13}{'Peers':>5}  Xmit Queue   PeerQ        Mean   Pacing Time   Multicast    Pending"]
    for ifn in sorted(p.enabled):
        if ifn in p.passive:
            continue
        peers = sum(1 for n in info["nbrs"] if n["if"] == ifn)
        o.append(f"{short(ifn):<13}{peers:>5}        0/0       0/0           1       0/0            50           0")
    return "\n".join(o)


def rip_database(net: Network, d: Device) -> str:
    info = net.rip.get(d.name)
    if not info:
        return ""
    o = []
    for r in sorted(net.rib[d.name], key=lambda r: (int(r.net.network_address), r.net.prefixlen)):
        if r.code == "C" and r.hops[0][1] in info["proc"].enabled:
            o += [f"{r.net}    directly connected, {r.hops[0][1]}"]
        elif r.code.startswith("R"):
            o += [f"{r.net}"] + [f"    [{r.metric}] via {nh}, {hms(int(net.now) % 30)}, {ifn}" for nh, ifn in r.hops]
    return "\n".join(o)


def ospf_database(net: Network, d: Device) -> str:
    p = next(iter(d.ospf.values()), None)
    if not p:
        return ""
    rids = {p.active_rid: d.name}
    todo = [d.name]
    while todo:
        x = todo.pop()
        for n in net.ospf_nbrs.get(x, []):
            if n.routes and n.rid not in rids:
                rids[n.rid] = n.dev
                todo.append(n.dev)
    o = ["", f"            OSPF Router with ID ({p.active_rid}) (Process ID {p.pid})", "", "                Router Link States (Area 0)", "",
         f"{'Link ID':<16}{'ADV Router':<16}{'Age':<12}{'Seq#':<11}Link count"]
    for r in sorted(rids, key=lambda r: ipaddress.ip_address(r)):
        o.append(f"{r:<16}{r:<16}{'104':<12}{'0x80000003':<11}{len(net.ospf_en[rids[r]])}")
    drs = [(dn, i) for (dn, i), role in net.dr_role.items() if role == "DR" and dn in rids.values()
           and any(n.local_if == i for n in net.ospf_nbrs[dn])]
    if drs:
        o += ["", "                Net Link States (Area 0)", "", f"{'Link ID':<16}{'ADV Router':<16}Age"]
        for dn, i in sorted(drs):
            o.append(f"{net.ifc(dn, i).ip:<16}{[r for r, x in rids.items() if x == dn][0]:<16}104")
    return "\n".join(o)


def fingerprint(d: Device) -> str:
    """Configuration identity of a device: used to tell real changes from navigation."""
    if d.kind == "pc":
        f = next(iter(d.interfaces.values()))
        return f"{f.ip}/{f.plen} {d.default_gateway}"
    return running_config(d)
