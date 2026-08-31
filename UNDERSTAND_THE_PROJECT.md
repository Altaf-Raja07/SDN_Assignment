# Understanding Your SDN Load Balancer Project  
## A Beginner-Friendly Step-by-Step Guide

This guide walks you through the project **command by command**, explaining what each thing does and what you should see.  I use plain, simple words and define every term.

---

## Part 0 – What Is This Project?

**Short answer:** You built a **Software Defined Networking (SDN) load balancer**.  
- A computer (POX) makes smart decisions about how to forward network traffic.  
- Four client computers (h1–h4) want to reach a website at IP `10.1.2.3`.  
- Four server computers (h5–h8) actually hold that website.  
- Everything is simulated on your own computer with Mininet and Open vSwitch.

---

## Part 1 – Check Your Environment

Open **Terminal A** and run these commands one by one.

### 1.1  Check your POX folder

**Command:**
```bash
ls -la ~/pox/
```

**What it does:** Lists everything in your pox folder.  
**Expected output will include:** `ext/`, `pox.py`, `.git/`.  
That means the code files are there.

---

### 1.2  Check which branch you’re on

**Command:**
```bash
git -C ~/pox branch --show-current
```

**What it does:** Shows what POX branch is active.  
**What you should see:** `carp`  
**Why it matters:** The assignment says to use exactly this branch.

---

### 1.3  Check Python versions

**Command:**
```bash
python --version
```

**What it returns:** `Python 2.7.18` (if you ran `pyenv shell 2.7.18` first).  

**Term explained:**  
- **pyenv:** Manager that holds multiple Python versions side by side.  
- **Python 2.7.18:** Old version needed for POX.

---

### 1.4  Check Mininet

**Command:**
```bash
mn --version
```

**What it returns:** `2.3.0`  
**Why:** Shows Mininet is installed.

---

### 1.5  Check Open vSwitch (OVS)

**Command:**
```bash
ovs-vsctl --version | head -1
```

**What it returns:** `ovs-vsctl (Open vSwitch) 3.7.1`  
**Why:** Your virtual switch software.

---

### 1.6  Clean up old virtual networks

**Command:**
```bash
sudo mn -c
```

**What it does:** Removes everything created by previous runs.  
**You might need to type your password once.**  
**Term:** `sudo` = “superuser do” – lets you run commands that need admin rights.

---

## Part 2 – Start the POX Controller

Open a **new terminal (Terminal B)** for this part.

### 2.1  Go to POX folder

**Command:**
```bash
cd ~/pox
```

### 2.2  Start POX with your load balancer code

**Command:**
```bash
PYENV_VERSION=2.7.18 ./pox.py log.level --DEBUG SimpleLoadBalancer --ip=10.1.2.3 --servers=10.0.0.5,10.0.0.6,10.0.0.7,10.0.0.8
```

**What you’re typing:**
- `./pox.py` = run the POX program
- `log.level --DEBUG` = print every small detail (helps debug)
- `SimpleLoadBalancer` = your special code (in `~/pox/ext/SimpleLoadBalancer.py`)
- `--ip=10.1.2.3` = the public address clients will use
- `--servers=10.0.0.5,10.0.0.6,10.0.0.7,10.0.0.8` = real servers behind the load balancer

**Expected live output (copy by hand):**

```
INFO:SimpleLoadBalancer:Loading Simple Load Balancer module
INFO:SimpleLoadBalancer:Simple Load Balancer initialized
INFO:SimpleLoadBalancer:Service IP: 10.1.2.3
INFO:SimpleLoadBalancer:Servers: [IPAddr('10.0.0.5'), IPAddr('10.0.0.6'), IPAddr('10.0.0.7'), IPAddr('10.0.0.8')]
INFO:core:POX 0.2.0 (carp) is up.
DEBUG:openflow.of_01:Listening on 0.0.0.0:6633
```

**Important:** Leave Terminal B open.  This is the “brain” of your project.

---

## Part 3 – Start Mininet (the Virtual Network)

Switch back to **Terminal A** (or a third terminal).  Mininet creates the fake computers.

### 3.1  Build the network

**Command:**
```bash
sudo mn --topo single,8 --mac --switch ovsk --controller remote
```

**What it does:**
- `sudo` – administrative rights (you’ll type the password once)
- `mn` – run Mininet
- `--topo single,8` – one switch with 8 computers attached
- `--mac` – give each computer a unique MAC address
- `--switch ovsk` – use Open vSwitch (“ OVS kernel switch”)
- `--controller remote` – POX is elsewhere (where you just started it)

**You will see the `mininet>` prompt.**  That means the network exists.

---

## Part 4 – Connect POX to the Switch

Your virtual switch needs to know it should talk to your POX brain on port 6633 using OpenFlow 1.0.

**Command (still at `mininet>` prompt):**
```bash
sh ovs-vsctl set bridge s1 protocols=OpenFlow10
```

**Term explained:**
- `bridge s1` – the switch named “s1”
- `protocols=OpenFlow10` – tell OVS to speak the language version 1.0 (older compatible with POX).

**Back in Terminal B (where you started POX):**

You should now see lines like:

```
INFO:openflow.of_01:[00-00-00-00-00-01 3] connected
INFO:SimpleLoadBalancer:Switch connected to Simple Load Balancer
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.5
INFO:SimpleLoadBalancer:Sent ARP request for server 10.0.0.6
...
INFO:SimpleLoadBalancer:Learned server 10.0.0.5 MAC 00:00:00:00:00:05 on port 5
INFO:SimpleLoadBalancer:Learned server 10.0.0.6 MAC 00:00:00:00:00:06 on port 6
...
```

These lines tell you:
1. Switch “connected” → POX knows it exists.
2. “Sent ARP request” → POX asked servers “who are you?”
3. “Learned” → Servers replied with their MAC addresses and which port they came in on.

**This proves server discovery is working!**

---

## Part 5 – Check What Computers Exist

**Command (at `mininet>` prompt):**
```bash
dump
```

**What you see:** List of each computer (h1, h2, …, h8) and its IP/MAC.

**Expected around:**
```
h1    10.0.0.1  00:00:00:00:00:01 ...
h5    10.0.0.5  00:00:00:00:00:05 ...
```

---

## Part 6 – Test ARP (Address Resolution Protocol)

**Goal:** Make sure your load balancer answers when a client asks “who owns 10.1.2.3?”

### 6.1 – Check h1’s ARP table

**Command:**
```bash
h1 arp -n
```

**Expected:** Empty at first.

### 6.2 – Ping the service IP

**Command:**
```bash
h1 ping -c 1 10.1.2.3
```

**What happens:** h1 tries to reach `10.1.2.3`.  It asks “what is its MAC?”

### 6.3 – Check ARP again

**Command:**
```bash
h1 arp -n
```

**Now see:**
```
10.1.2.3     ether   0a:00:00:00:00:01   CY   lo     0   0   0
```

- `10.1.2.3` = the service IP
- `0a:00:00:00:00:01` = the fake load balancer MAC (0A = hex for 10)

**Meaning:** The protocol worked.  Client h1 learned “10.1.2.3’s address is MAC 0A:00:00:00:00:01”.

---

## Part 7 – Test Full Ping from All Clients

### 7.1 – Ping from h1

**Command:**
```bash
h1 ping -c 5 10.1.2.3
```

**What you should see:**
```
PING 10.1.2.3 (10.1.2.3) 56(84) bytes of data.
64 bytes from 10.1.2.3: icmp_seq=1 ttl=64 time=45 ms
64 bytes from 10.1.2.3: icmp_seq=2 ttl=64 time=0.05 ms
64 bytes from 10.1.2.3: icmp_seq=3 ttl=64 time=0.06 ms
64 bytes from 10.1.2.3: icmp_seq=4 ttl=64 time=0.06 ms
64 bytes from 10.1.2.3: icmp_seq=5 ttl=64 time=0.06 ms
5 packets transmitted, 4 received, 20% packet loss
```

**Explanation of “20% loss”:** The first ping takes longer (~45 ms) because:
1. h1 asks for MAC → gets answer from POX
2. POX picks a random server (e.g., 10.0.0.5)
3. POX installs a flow rule in the switch
4. After that, pings fly through the flow instantly (0.05 ms)

---

### 7.2 – Repeat for h2, h3, h4

**Commands:**
```bash
h2 ping -c 5 10.1.2.3
h3 ping -c 5 10.1.2.3
h4 ping -c 5 10.1.2.3
```

Each should show similar 20% first-packet loss, then fast subsequent packets.

**Term: RTT** – Round-Trip Time.  45 ms then 0.05 ms proves the flow was installed.

---

## Part 8 – See the Switch’s Flow Table

OpenFlow = the language that lets the controller program the switch.

**Command (at `mininet>` prompt):**
```bash
sh ovs-ofctl -O OpenFlow10 dump-flows s1
```

**Important flags:**
- `-O OpenFlow10` = use version 1.0 (or just `ovs-ofctl dump-flows s1` on this OVS)

**What you’ll see (example):**

```
NXST_FLOW reply: 
 cookie=0x0, duration=3.5s, table=0, n_packets=4, n_bytes=392, idle_timeout=10, idle_age=0, priority=10,ip,nw_src=10.0.0.1,nw_dst=10.1.2.3 actions=mod_dl_src:0a:00:00:00:00:01,mod_dl_dst:00:00:00:00:00:05,mod_nw_dst:10.0.0.5,output:5
 cookie=0x0, duration=3.4s, table=0, n_packets=4, n_bytes=392, idle_timeout=10, idle_age=0, priority=10,ip,nw_src=10.0.0.5,nw_dst=10.0.0.1 actions=mod_dl_src:0a:00:00:00:00:01,mod_dl_dst:00:00:00:00:00:01,mod_nw_src:10.1.2.3,output:1
```

**Reading this line by line:**
- `cookie=0x0` – internal id, can ignore
- `duration=3.5s` – how long ago this flow was installed
- `n_packets=4` – packets that passed (proves flow worked!)
- `idle_timeout=10` – delete if idle for 10 seconds
- `priority=10` – lower number = lower priority (our flows)
- `ip,nw_src=10.0.0.1,nw_dst=10.1.2.3` – **WHAT it matches:** traffic FROM 10.0.0.1 TO 10.1.2.3 (service)
- `actions=mod_dl_src:…,mod_dl_dst:00:00:00:00:00:05,mod_nw_dst:10.0.0.5,output:5` – **WHAT to do:**
  - change source MAC to fake LB MAC
  - change destination MAC to server’s MAC
  - change destination IP to server’s IP
  - send it out port 5 (where the server lives)

---

## Part 9 – See Which Server Was Randomly Chosen

**Command (in POX terminal, or capture):**
```bash
grep "assigned to server" /tmp/pox.log   # if you saved log
# or just look in Terminal B output
```

You should see lines like:
```
INFO:SimpleLoadBalancer:Client 10.0.0.1 assigned to server 10.0.0.5
INFO:SimpleLoadBalancer:Client 10.0.0.2 assigned to server 10.0.0.8
```

**Goal achieved:** Each client picked a random server from the pool {h5, h6, h7, h8}.

---

## Part 10 – Test Idle Timeout (Flow Expiration)

### 10.1  Count flows now

**Command:**
```bash
ovs-ofctl dump-flows s1 | wc -l
```

### 10.2  Wait 12 seconds

**Command:**
```bash
sleep 12
```

### 10.3  Count flows again

**Command:**
```bash
ovs-ofctl dump-flows s1 | wc -l
```

**Result:** The number should drop to near zero (just the header lines).  
**Why:** Your flows have `idle_timeout=10`.  After 10 seconds of no use, they vanish.

### 10.4  Ping again

**Command:**
```bash
h1 ping -c 3 10.1.2.3
ovs-ofctl dump-flows s1
```

**Result:** Two flows appear with fresh `duration=~5s`.  Timeout works!

---

## Part 11 – Verify All Servers

**Commands:**
```bash
h5 ping -c 3 10.0.0.1   # server tests client directly
h5 ping -c 3 10.1.2.3  # server through the LB
```

**Interpretation:**
- `h5→10.0.0.1` should fail (no route; servers don’t know about each other)
- `h5→10.1.2.3` goes through LB flow as reverse traffic

---

## Part 12 – Quick Summary of Terms

| Term | Meaning in Simple Words |
|------|-------------------------|
| **SDN** | “Software Defined Networking” – separates brain (controller) from roads (switches) |
| **Switch** | A network hub that forwards traffic; rules tell it where to send |
| **Controller (POX)** | The brain – decides where each packet goes |
| **OpenFlow** | The language the switch understands |
| **Flow** | A “set of instructions” for handling a certain type of traffic |
| **FlowMod** | Message that adds/changes/deletes flows |
| **PacketIn** | Message switch sends to controller when it doesn’t know what to do |
| **Idle timeout** | If a flow is unused for X seconds, delete it |
| **ARP** | “Address Resolution Protocol” – asks “what is your MAC?” |
| **LB** | Load Balancer – distributes traffic among servers |
| **mac** | 6 numbers that identify a network device (like a MAC address card) |
| **port** | Which of the 8 wires on the switch the device is plugged into |

---

## Part 13 – Cleanup the Virtual Network

When you’re done:

**Commands:**
```bash
exit    # leaves mininet> prompt
sudo mn -c   # cleans up
```

In Terminal B, press `Ctrl C` to stop POX.

---

## Visual Aids (Try to Take Screenshots)

Save these in `~/sdn_assignment_evidence/`:

| Image | What to Capture |
|-------|-----------------|
| `01_environment.png` | `ls`, git branch, python version, mn/ovs versions |
| `02_python27.png` | `python --version` shows 2.7.18 |
| `03_pox_carp.png` | POX startup log |
| `04_mininet_learning_switch.png` | `sudo mn --test pingall` from earlier exercise |
| `05_load_balancer_start.png` | POX with SimpleLoadBalancer running |
| `06_server_arp_discovery.png` | “Learned server … on port X” lines |
| `07_client_h1.png` | `h1 ping -c5 10.1.2.3` output |
| `11_flow_table.png` | `ovs-ofctl dump-flows s1` output |
| `12_distribution.png` | “Client assigned to server” lines |
| `13_final_test.png` | Empty flow after 12 sec, then flows re-install |

---

## When Something Goes Wrong

| Symptom | What to Check |
|---------|---------------|
| `ovs-ofctl dump-flows` shows nothing | Did you run `ovs-vsctl set bridge s1 protocols=OpenFlow10`? |
| `INFO:openflow.of_01:[None 2] Socket error` | Did POX connect *before* Mininet? Or did you restart Mininet after? |
| `command not found: python` | Did you activate pyenv? `pyenv shell 2.7.18` or `PYENV_VERSION=2.7.18` |

---

That’s the complete journey.  Run each command in order, compare your output to the examples, and you’ll understand exactly how your SDN load balancer works!
