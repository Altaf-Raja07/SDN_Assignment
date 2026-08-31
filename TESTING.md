# SDN Simple Load Balancer — Manual Testing Guide

This guide lets you verify **every requirement** of the assignment on the current Ubuntu environment. All commands were verified on the fixed implementation (`~/pox/ext/SimpleLoadBalancer.py`, POX `carp`, Python `2.7.18`, Mininet `2.3.0`, OVS `3.7.1`).

**Topology (assignment-exact):**
- Switch: `s1` (OVS)
- Clients: `h1=10.0.0.1`, `h2=10.0.0.2`, `h3=10.0.0.3`, `h4=10.0.0.4`
- Servers: `h5=10.0.0.5`, `h6=10.0.0.6`, `h7=10.0.0.7`, `h8=10.0.0.8`
- Service / public IP: `10.1.2.3`
- Fake LB MAC (client-facing): `0A:00:00:00:00:01`
- Controller: `127.0.0.1:6633`, OpenFlow `1.0`

**Critical fix:** OVS 3.7 defaults to OpenFlow 1.3+. Force `OpenFlow10` or flow mods are silently dropped and `ovs-ofctl dump-flows` stays empty.

---

## 0. Prerequisites — Check Environment

Open a terminal and run:

```bash
# POX branch and log
git -C ~/pox branch --show-current
# should print: carp
git -C ~/pox log --oneline -3

# Python 2.7 for POX
PYENV_VERSION=2.7.18 python --version
# Python 2.7.18

# Mininet + OVS
mn --version
ovs-vsctl --version | head -1
ovs-ofctl --version | head -1
python3 --version

# Syntax check controller
PYENV_VERSION=2.7.18 python -m py_compile ~/pox/ext/SimpleLoadBalancer.py && echo "compile OK"

# Clean any stale Mininet state (do before every test)
sudo mn -c
```

**Expected:** `carp` branch, Python `2.7.18`, `compile OK`, no errors.

---

## 1. Start POX Controller (Terminal 1)

**Terminal 1** — keep this running:

```bash
cd ~/pox
PYENV_VERSION=2.7.18 ./pox.py log.level --DEBUG SimpleLoadBalancer --ip=10.1.2.3 --servers=10.0.0.5,10.0.0.6,10.0.0.7,10.0.0.8
```

**What to look for (assignment §6 / §9 A-B):**
```
INFO:SimpleLoadBalancer:Loading Simple Load Balancer module
INFO:SimpleLoadBalancer:Simple Load Balancer initialized
INFO:SimpleLoadBalancer:Service IP: 10.1.2.3
INFO:SimpleLoadBalancer:Servers: [IPAddr('10.0.0.5'), IPAddr('10.0.0.6'), IPAddr('10.0.0.7'), IPAddr('10.0.0.8')]
INFO:core:POX 0.2.0 (carp) is up.
DEBUG:openflow.of_01:Listening on 0.0.0.0:6633
```
**Do NOT** start Mininet until you see `Listening on 0.0.0.0:6633`.

Leave this terminal open. All later logs appear here.

---

## 2. Start Mininet (Terminal 2)

**Terminal 2** — new terminal/tab:

```bash
sudo mn --topo single,8 --mac --switch ovsk --controller remote
```

You will get the `mininet>` prompt. **Immediately force OpenFlow 1.0** (in the same Mininet CLI):

```bash
mininet> sh ovs-vsctl set bridge s1 protocols=OpenFlow10
mininet> sh ovs-vsctl get bridge s1 protocols
# should print: ["OpenFlow10"]
```

Check the controller log in **Terminal 1** — you must see (§9 B-C):

```
INFO:openflow.of_01:[00-00-00-00-00-01 3] connected
INFO:SimpleLoadBalancer:Switch connected to Simple Load Balancer
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.5
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.6
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.7
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.8
INFO:SimpleLoadBalancer:Learned server 10.0.0.5 MAC 00:00:00:00:00:05 on port 5
INFO:SimpleLoadBalancer:Learned server 10.0.0.6 MAC 00:00:00:00:00:06 on port 6
INFO:SimpleLoadBalancer:Learned server 10.0.0.7 MAC 00:00:00:00:00:07 on port 7
INFO:SimpleLoadBalancer:Learned server 10.0.0.8 MAC 00:00:00:00:00:08 on port 8
```

**Test item:** `Server ARP discovery (§9 C)` — PASS if 4 `Learned server` lines appear.

**Optional sanity — learning-switch baseline:**
In `Terminal 1` try `PYENV_VERSION=2.7.18 ./pox.py forwarding.l2_learning` instead, then in Mininet `pingall` should give `0% dropped (56/56 received)`. Return to load-balancer test after.

---

## 3. Verify Host Addresses (still in Mininet CLI)

```bash
mininet> dump
# Should show h1..h8 with IPs 10.0.0.1..10.0.0.8
mininet> h1 ifconfig
mininet> h5 ifconfig
```

**Check:** `h1 10.0.0.1 / 00:00:00:00:00:01` … `h8 10.0.0.8 / 00:00:00:00:00:08` (assignment §5).

---

## 4. Client ARP Handling — Proxy ARP (§9 D)

Still in Mininet, test ARP for the service IP:

```bash
mininet> h1 arp -n
mininet> h1 ping -c 1 10.1.2.3
mininet> h1 arp -n
```

**Terminal 1 log expected:**
```
INFO:SimpleLoadBalancer:Learned client 10.0.0.1 MAC 00:00:00:00:00:01 on port 1
```

**Check:** `h1 arp -n` should now show `10.1.2.3 at 0A:00:00:00:00:01` — the fake LB MAC (§6 / §8). Same for `h2`, `h3`, `h4`.

Also test server→client ARP proxy:

```bash
mininet> h5 ping -c1 10.0.0.1
```

**Terminal 1 expected:** `Proxied ARP reply for client 10.0.0.1`

---

## 5. Client → Service IP — End-to-End Ping (§9 E-H, Q)

Run for **each** client sequentially:

```bash
mininet> h1 ping -c 5 10.1.2.3
mininet> h2 ping -c 5 10.1.2.3
mininet> h3 ping -c 5 10.1.2.3
mininet> h4 ping -c 5 10.1.2.3
```

**Expected per ping (real verified output):**
```
PING 10.1.2.3 56(84) bytes
64 bytes from 10.1.2.3: icmp_seq=2 ttl=64 time=~20-50 ms
64 bytes from 10.1.2.3: icmp_seq=3 ttl=64 time=0.05 ms
64 bytes from 10.1.2.3: icmp_seq=4 ttl=64 time=0.05 ms
64 bytes from 10.1.2.3: icmp_seq=5 ttl=64 time=0.05 ms
5 packets transmitted, 4 received, 20% packet loss
```

**Why 20% loss?** First packet is `PacketIn` while flow not yet installed (ARP + flow install race). Next 4 use the installed flow (RTT <1 ms). Document this honestly — do **not** claim 0% if you see 20% (assignment §21).

**Terminal 1 log after each ping:**
```
INFO:SimpleLoadBalancer:Client 10.0.0.X assigned to server 10.0.0.Y
INFO:SimpleLoadBalancer:Installed client 10.0.0.X -> server 10.0.0.Y flow
INFO:SimpleLoadBalancer:Installed server 10.0.0.Y -> client 10.0.0.X flow
```

---

## 6. Backend Selection — Random (§9 I, §10)

**Terminal 1:** Observe assignments:

```bash
grep "assigned to server" ~/sdn_assignment_evidence/pox.log
# or watch live in Terminal 1
```

**Expected:** Random `h5..h8` per client, e.g.:

```
Client 10.0.0.1 assigned to server 10.0.0.6
Client 10.0.0.2 assigned to server 10.0.0.6
Client 10.0.0.3 assigned to server 10.0.0.5
Client 10.0.0.4 assigned to server 10.0.0.7
```

**Note:** Two clients colliding on `.6` is **valid** for true random with N=4. Re-run after clean restart (`sudo mn -c`, restart POX) to see different mapping. Do **not** claim “balanced” just because 4 different servers appeared once (§10).

---

## 7. OpenFlow Flow-Table Inspection — Critical (§11, §9 J-L)

**After each `hX ping`, immediately run:**

```bash
mininet> sh ovs-ofctl -O OpenFlow10 dump-flows s1
# Also works without flag on this OVS:
mininet> sh ovs-ofctl dump-flows s1
```

**Expected — 2 flows per active client (forward + reverse), example after h1:**

```
NXST_FLOW reply (xid=0x4):
 cookie=0x0, duration=5.092s, table=0, n_packets=4, n_bytes=392, idle_timeout=10, idle_age=1, priority=10,ip,nw_src=10.0.0.1,nw_dst=10.1.2.3 actions=mod_dl_src:0a:00:00:00:00:01,mod_dl_dst:00:00:00:00:00:06,mod_nw_dst:10.0.0.6,output:6
 cookie=0x0, duration=5.052s, table=0, n_packets=4, n_bytes=392, idle_timeout=10, idle_age=1, priority=10,ip,nw_src=10.0.0.6,nw_dst=10.0.0.1 actions=mod_dl_src:0a:00:00:00:00:01,mod_dl_dst:00:00:00:00:00:01,mod_nw_src:10.1.2.3,output:1
```

**Checklist (assignment §7):**
- [ ] `nw_src` = client IP, `nw_dst` = service IP (forward)
- [ ] `nw_src` = server IP, `nw_dst` = client IP (reverse)
- [ ] `dl_type=0x800` (`ip`)
- [ ] `actions` contain `mod_dl_src:0a:...01`, `mod_dl_dst:server/client MAC`, `mod_nw_dst/src:server/service IP`, `output:correct port`
- [ ] `idle_timeout=10`, `priority=10`
- [ ] `n_packets` increments (proves flow is used, not packet_in every time)

**If empty:** You forgot `protocols=OpenFlow10`. Run `sh ovs-vsctl set bridge s1 protocols=OpenFlow10` **before** traffic and re-ping.

---

## 8. Repeated Traffic — Dataplane (§9 M)

```bash
mininet> h1 ping -c 3 10.1.2.3
```

**Expected:** First packet still ~0.4 ms (flow already exists, no packet_in), next <0.07 ms, no new `Installed … flow` log (flow reused). Check `n_packets` grew in dump.

---

## 9. Idle Timeout Verification (§9 N, §13)

```bash
mininet> sh ovs-ofctl -O OpenFlow10 dump-flows s1
# Note number of flows
mininet> sh sleep 12
mininet> sh ovs-ofctl -O OpenFlow10 dump-flows s1
```

**Expected:** After 12 s idle → `NXST_FLOW reply (xid=0x4):` with **no entries** (empty). Then:

```bash
mininet> h1 ping -c 3 10.1.2.3
mininet> sh ovs-ofctl -O OpenFlow10 dump-flows s1
```

**Expected:** Flows re-appear with `duration ~5s`, `n_packets=2`. Proves `idle_timeout 10` works (§6.15).

---

## 10. Multiple Clients & Distribution (§9 O-P)

```bash
mininet> h1 ping -c2 10.1.2.3 & h2 ping -c2 10.1.2.3 & h3 ping -c2 10.1.2.3 & h4 ping -c2 10.1.2.3
# wait
mininet> sh ovs-ofctl -O OpenFlow10 dump-flows s1 | grep "nw_src"
```

**Expected:** 4 forward flows (one per client) + 4 reverse. Use `grep "assigned"` to build table:

| Client | Client IP | Selected Server | Server IP | Result |
|--------|-----------|-----------------|-----------|--------|
| h1 | 10.0.0.1 | h6 | 10.0.0.6 | Successful |
| h2 | 10.0.0.2 | h6 | 10.0.0.6 | Successful |
| … | … | … | … | … |

---

## 11. Packet Rewriting Verification (§6.9-13)

For transparency, the controller does:

- **C→S:** `10.1.2.3 → server IP` (dst IP), `src MAC → LB MAC`, `dst MAC → server MAC`
- **S→C:** `server IP → 10.1.2.3` (src IP), `src MAC → LB MAC`, `dst MAC → client MAC`

**Already proven** by flow `actions` above. Optionally capture:

```bash
mininet> h1 tcpdump -i h1-eth0 -n &
mininet> h5 tcpdump -i h5-eth0 -n &
mininet> h1 ping -c2 10.1.2.3
# h5 should see src 10.0.0.1 dst 10.0.0.5, h1 should see src 10.1.2.3
```

---

## 12. Handle IPv6 Noise (§8, §17)

Modern Ubuntu sends IPv6 multicast → old code logged `Unknown Packet type: 34525` (0x86DD). Fixed code now does:

```bash
# Terminal 1 should NOT flood with Unknown Packet
# Should show DEBUG only:
grep "Ignoring packet type: 34525" ~/sdn_assignment_evidence/pox.log | head
```

**Expected:** `DEBUG:SimpleLoadBalancer:Ignoring packet type: 34525` (no `INFO Unknown Packet`).

---

## 13. Clean Shutdown

```bash
mininet> exit
sudo mn -c
# In Terminal 1: Ctrl-C to stop POX
```

---

## Results Table Template (§16)

Create for your report:

| Test | Command | Expected | Actual | Status |
|------|---------|----------|--------|--------|
| POX start | `PYENV_VERSION=2.7.18 ./pox.py SimpleLoadBalancer --ip=10.1.2.3 --servers=10.0.0.5,10.0.0.6,10.0.0.7,10.0.0.8` | Listening on 0.0.0.0:6633 | … | PASS |
| Switch connect | `ovs-vsctl set bridge s1 protocols=OpenFlow10` | `[00-...-01 3] connected` | … | PASS |
| Server discovery | — | Learned .5→port5 … .8→port8 | … | PASS |
| h1→service | `h1 ping -c5 10.1.2.3` | 4/5 rx, flow installed | … | PASS |
| Flow table | `ovs-ofctl -O OpenFlow10 dump-flows s1` | 2 flows per client, idle 10 | … | PASS |
| Idle timeout | `sleep 12; dump-flows` | empty then reinstall | … | PASS |

---

## Evidence to Collect (§12)

Create `~/sdn_assignment_evidence/` with:

```
01_environment.png — lsb_release, git branch carp, python versions
02_python27.png — PYENV_VERSION=2.7.18 python --version
03_pox_carp.png — POX startup log
04_mininet_learning_switch.png — pingAll 0% dropped
05_load_balancer_start.png — POX SimpleLoadBalancer start
06_server_arp_discovery.png — grep Learned server
07_client_h1.png .. 10_client_h4.png — each ping
11_flow_table.png — ovs-ofctl dump
12_distribution.png — grep assigned to server
13_final_test.png — idle timeout + re-ping
```

Automated logs already in `~/sdn_assignment_evidence/pox.log` (102 lines) and `mininet_test.log` (182 lines).

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ovs-ofctl dump-flows` empty despite `Installed flow` log | OVS not forced to OF10 | `sh ovs-vsctl set bridge s1 protocols=OpenFlow10` **before** traffic |
| `Unknown Packet type: 34525` floods | IPv6 ND, not required | Updated code ignores via `DEBUG`; pull latest `SimpleLoadBalancer.py` |
| `sudo mn --test pingall` fails | stale bridges | `sudo mn -c` before every run |
| POX dies on start | wrong Python | `PYENV_VERSION=2.7.18 ./pox.py ...` (not system 3.14) |
| `20% packet loss` every ping | expected | first PacketIn vs flow race → 4/5 succeed, dataplane RTT <1 ms proves flow works |

---

## Automated Full Test (one-command)

If you prefer the verified automated script (used for the report):

```bash
# Terminal 1: start POX in background
cd ~/pox
PYENV_VERSION=2.7.18 nohup python ./pox.py log.level --DEBUG SimpleLoadBalancer --ip=10.1.2.3 --servers=10.0.0.5,10.0.0.6,10.0.0.7,10.0.0.8 > /tmp/pox.log 2>&1 &
# Terminal 2:
sudo python3 /tmp/sdn_test/run_test.py
# Check:
cat /tmp/pox.log | grep "assigned to server"
sudo ovs-ofctl -O OpenFlow10 dump-flows s1
```

All logs will also be copied to `~/sdn_assignment_evidence/` as in the report.

---

## Final Validation Checklist (assignment §20)

Before submitting, confirm:

- [ ] Correct topology `single,8` with `s1`
- [ ] Clients `10.0.0.1–4`, servers `10.0.0.5–8`, service `10.1.2.3`, fake MAC `0A:00:00:00:00:01`
- [ ] POX `carp` 0.2.0, Python `2.7.18`
- [ ] Server MAC/port discovery via proactive ARP
- [ ] Client MAC/port learning via proxy ARP
- [ ] Random `update_lb_mapping` per new client
- [ ] Forward & reverse flows with correct IP/MAC rewriting
- [ ] `idle_timeout=10` verified (empty after 12 s)
- [ ] Flow table **actually visible** via `ovs-ofctl -O OpenFlow10 dump-flows s1`
- [ ] `h1–h4 ping 10.1.2.3` each 4/5 rx, end-to-end via service IP

Never fabricate flow dumps — copy real `ovs-ofctl` output into your report (see `mininet_test.log` for reference real dumps).

