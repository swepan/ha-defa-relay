# DEFA Balancer Relay for Home Assistant

A small Python service that receives multicast packets from a DEFA Balancer
network and forwards valid packets as unicast traffic to Home Assistant.

## Why this relay is required

The DEFA Balancer and Home Assistant are located on different VLANs.

The Home Assistant DEFA Balancer integration depends on multicast network
traffic. Multicast traffic is normally limited to the local VLAN and is not
automatically forwarded between the DEFA VLAN and the Home Assistant VLAN.

This relay solves the problem by:

1. Listening for DEFA Balancer multicast packets on the DEFA VLAN.
2. Receiving packets from multicast group `234.222.250.1` on UDP port `57082`.
3. Validating the expected packet length.
4. Forwarding valid packets as unicast traffic to Home Assistant.
5. Recreating the multicast listener if no packets are received within the
   configured timeout.

The relay does not replace the DEFA Balancer integration in Home Assistant.
It transports the required network packets between the VLANs.

## Network flow

```text
DEFA Balancer
      |
      | Multicast UDP 234.222.250.1:57082
      v
DEFA relay
192.168.40.111
      |
      | Inter-VLAN firewall
      | Unicast UDP 57082
      v
Home Assistant
192.168.59.111
      |
      v
DEFA Balancer integration
```

## Current network configuration

| Setting | Value |
|---|---|
| DEFA relay IP | `192.168.40.111` |
| Home Assistant IP | `192.168.59.111` |
| DEFA multicast group | `234.222.250.1` |
| UDP port | `57082` |
| Expected packet length | `54` bytes |
| Packet timeout | `10` seconds |
| Relay network interface | `eth0` |

Change these values when using the relay in another network environment.

## Firewall and inter-VLAN routing

A firewall or router provides routing between the DEFA relay VLAN and the
Home Assistant VLAN.

The following firewall rule is required:

```text
Source:      192.168.40.111
Destination: 192.168.59.111
Protocol:    UDP
Port:        57082
Action:      Allow
```

In short:

```text
192.168.40.111 -> 192.168.59.111, UDP 57082
```

Only the relay IP needs permission to send the forwarded UDP traffic to the
Home Assistant IP. It is not necessary to allow the entire DEFA VLAN to reach
Home Assistant.

The firewall must also provide a valid route between the relay VLAN and the
Home Assistant VLAN.

## Repository files

```text
defa_relay.py       Python multicast-to-unicast relay
defa-relay.service  systemd service definition
defa.cfg.example    Example configuration
defa.cfg            Active local configuration, excluded from Git
README.md           Installation and operation documentation
.gitignore          Files excluded from Git
```

Local configuration, Python cache files, backup files, and temporary files are
excluded from Git.

## Requirements

- A Debian-based or other systemd-based Linux environment
- Python 3
- `iproute2`
- Connection to the DEFA VLAN
- Routed access from the relay VLAN to the Home Assistant VLAN
- Firewall permission from the relay IP to Home Assistant over UDP port `57082`
- Home Assistant with the DEFA Balancer integration
- Network interface named `eth0`, unless the service is adjusted

The current installation runs in a dedicated Proxmox LXC container.

## Installation

### 1. Clone the repository

```bash
cd /root
git clone https://github.com/swepan/ha-defa-relay.git
cd /root/ha-defa-relay
```

### 2. Install required packages

```bash
apt update
apt install -y python3 iproute2
```

### 3. Create the active configuration

```bash
cp defa.cfg.example defa.cfg
chmod 0600 defa.cfg
nano defa.cfg
```

Example configuration:

```ini
DEFA_MULTICAST_GROUP=234.222.250.1
DEFA_MULTICAST_PORT=57082
DEFA_INTERFACE_IP=192.168.40.111
HOME_ASSISTANT_IP=192.168.59.111
EXPECTED_PACKET_LENGTH=54
DEFA_PACKET_TIMEOUT=10
```

Change the IP addresses and other values to match the local network.

## Check the network interface

Display the available IPv4 interfaces and addresses:

```bash
ip -br -4 addr
```

The current service waits until `192.168.40.111` is available on `eth0`.

The startup check in `defa-relay.service` is:

```ini
ExecStartPre=/bin/sh -c 'until ip -4 addr show dev eth0 | grep -q "192.168.40.111/"; do sleep 2; done'
```

If the relay uses another interface name or IP address, update this line before
installing the service.

## Install the systemd service

Validate the service definition:

```bash
systemd-analyze verify /root/ha-defa-relay/defa-relay.service
```

Install it:

```bash
install -o root -g root -m 0644 \
  /root/ha-defa-relay/defa-relay.service \
  /etc/systemd/system/defa-relay.service
```

Reload systemd and enable the service:

```bash
systemctl daemon-reload
systemctl enable --now defa-relay.service
```

Wait a few seconds and check the result:

```bash
sleep 3
systemctl status defa-relay.service --no-pager -l
```

A working installation should show:

```text
Active: active (running)
```

The startup check should show:

```text
ExecStartPre=... status=0/SUCCESS
```

## Service hardening

The service uses moderate systemd hardening suitable for the dedicated LXC
container:

```ini
NoNewPrivileges=yes
PrivateTmp=yes
ProtectHome=read-only
ProtectSystem=full
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
```

`AF_NETLINK` is required because the `ip` command in `ExecStartPre` queries
network-interface information using the Linux Netlink interface.

Do not remove `AF_NETLINK` while using the current startup check. Without it,
the service may remain in `activating (start-pre)` and log:

```text
Cannot open netlink socket: Address family not supported by protocol
```

## Recommended file permissions

Apply the intended local permissions:

```bash
chown -R root:root /root/ha-defa-relay
chmod 0700 /root/ha-defa-relay
chmod 0755 /root/ha-defa-relay/defa_relay.py
chmod 0644 /root/ha-defa-relay/defa-relay.service
chmod 0600 /root/ha-defa-relay/defa.cfg
chmod 0644 /root/ha-defa-relay/defa.cfg.example
chmod 0644 /root/ha-defa-relay/README.md
chmod 0644 /root/ha-defa-relay/.gitignore
```

## Service management

### Check status

```bash
systemctl status defa-relay.service --no-pager -l
```

### Restart

```bash
systemctl restart defa-relay.service
```

### Stop

```bash
systemctl stop defa-relay.service
```

### Start

```bash
systemctl start defa-relay.service
```

### Check whether it is active

```bash
systemctl is-active defa-relay.service
```

Expected result:

```text
active
```

### Confirm the running process

```bash
ps -ef | grep '[d]efa_relay.py'
```

The expected program path is:

```text
/usr/bin/python3 /root/ha-defa-relay/defa_relay.py
```

## Logs

Show the latest 20 service messages:

```bash
journalctl -u defa-relay.service -n 20 --no-pager
```

Show messages from the current boot:

```bash
journalctl -u defa-relay.service -b --no-pager
```

Follow new messages:

```bash
journalctl -u defa-relay.service -f
```

Exit the live log using `Ctrl+C`.

Normal startup messages look like:

```text
Joined multicast group 234.222.250.1:57082 through interface 192.168.40.111
Forwarding packets from 234.222.250.1:57082 to 192.168.59.111:57082
```

The service does not necessarily log every forwarded packet. A quiet live log
does not by itself mean that the relay has stopped.

## Update an existing installation

Pull the latest changes:

```bash
cd /root/ha-defa-relay
git pull
```

Validate and install the updated service:

```bash
systemd-analyze verify \
  /root/ha-defa-relay/defa-relay.service

install -o root -g root -m 0644 \
  /root/ha-defa-relay/defa-relay.service \
  /etc/systemd/system/defa-relay.service
```

Reload and restart:

```bash
systemctl daemon-reload
systemctl restart defa-relay.service

sleep 3
systemctl status defa-relay.service --no-pager -l
```

The active `defa.cfg` is not replaced by `git pull` because it is excluded from
Git.

## Update the GitHub repository

Review local changes:

```bash
cd /root/ha-defa-relay
git status
git diff
```

Add the intended files:

```bash
git add defa_relay.py
git add defa-relay.service
git add defa.cfg.example
git add README.md
git add .gitignore
```

Review exactly what will be committed:

```bash
git diff --cached
```

Commit and push:

```bash
git commit -m "Update DEFA relay"
git push
```

Do not commit `defa.cfg`.

## Validate service hardening

Display systemd's service-security analysis:

```bash
systemd-analyze security defa-relay.service
```

The result is informational. Additional restrictions should not be enabled
without testing that multicast reception, unicast forwarding, and the network
interface startup check still work.

## Troubleshooting

### Service remains in `activating (start-pre)`

Check the interface and address:

```bash
ip -br -4 addr
```

Check the startup command:

```bash
grep '^ExecStartPre=' \
  /etc/systemd/system/defa-relay.service
```

Confirm that:

- The interface is named `eth0`.
- `192.168.40.111` is assigned to `eth0`.
- `AF_NETLINK` is included in `RestrictAddressFamilies`.

### Netlink address-family error

If the log contains:

```text
Cannot open netlink socket: Address family not supported by protocol
```

confirm that the service contains:

```ini
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
```

Then reload and restart:

```bash
systemctl daemon-reload
systemctl restart defa-relay.service
```

### Relay starts but Home Assistant receives no data

Verify the following:

1. The relay has joined multicast group `234.222.250.1`.
2. The DEFA VLAN allows the relay to receive UDP port `57082`.
3. The relay has a route to `192.168.59.111`.
4. The inter-VLAN firewall allows:
   `192.168.40.111 -> 192.168.59.111, UDP 57082`.
5. `EXPECTED_PACKET_LENGTH` matches the received DEFA packets.
6. The DEFA Balancer integration is configured in Home Assistant.

Check current logs:

```bash
journalctl -u defa-relay.service -b --no-pager
```

### Compare repository and installed service files

```bash
diff -u \
  /root/ha-defa-relay/defa-relay.service \
  /etc/systemd/system/defa-relay.service
```

No output means the files are identical.

### Confirm that the active configuration is excluded from Git

```bash
cd /root/ha-defa-relay
git check-ignore -v defa.cfg
```

Check all ignored files:

```bash
git status --short --ignored
```

## Security notes

- The active `defa.cfg` is excluded from Git.
- Do not commit passwords, tokens, API keys, or credentials.
- Review `git status` and `git diff --cached` before every commit.
- Restrict SSH access to the management network.
- Limit inter-VLAN traffic to the required relay-to-Home-Assistant rule.
- Keep the LXC container and Proxmox host updated.
- Use an unprivileged LXC container when compatible with the installation.
- Back up the container through Proxmox.

## License

No license has currently been specified.
