# DEFA Balancer Relay for Home Assistant

A small Python service that receives multicast packets from a DEFA Balancer
network and forwards valid packets as unicast traffic to Home Assistant.

## Why this relay is required

The DEFA Balancer and Home Assistant are located on different VLANs.

The DEFA Balancer integration depends on multicast network traffic. Multicast
traffic is normally limited to the local VLAN and is not automatically
forwarded between the DEFA VLAN and the Home Assistant VLAN.

This relay solves the problem by:

1. Listening for DEFA Balancer multicast packets on the DEFA VLAN.
2. Receiving packets from multicast group `234.222.250.1` on UDP port `57082`.
3. Validating the expected packet length.
4. Forwarding valid packets as unicast traffic to Home Assistant.
5. Recreating the multicast listener if no packets are received within the
   configured timeout.

The relay does not replace the DEFA Balancer integration in Home Assistant.
It only transports the required network packets between the VLANs.

## Network flow

```text
DEFA Balancer
     |
     | Multicast UDP 234.222.250.1:57082
     v
DEFA relay 192.168.40.111
     |
     | Unicast UDP 192.168.59.111:57082
     v
Home Assistant
     |
     v
DEFA Balancer integration
```

## Current installation

| Component | Address or value |
|---|---|
| DEFA relay | `192.168.40.111` |
| Home Assistant | `192.168.59.111` |
| Multicast group | `234.222.250.1` |
| UDP port | `57082` |
| Expected packet length | `54` bytes |
| Packet timeout | `10` seconds |
| Network interface | `eth0` |

Adjust these values for another network environment.

## Repository files

- `defa_relay.py` - Python multicast-to-unicast relay
- `defa-relay.service` - systemd service definition
- `defa.cfg.example` - Example configuration
- `defa.cfg` - Active local configuration, excluded from Git
- `.gitignore` - Files that must not be committed
- `README.md` - Installation and operation documentation

The following local files are excluded from Git:

- `defa.cfg`
- Python cache files
- Backup files
- Temporary files

## Requirements

- Debian or another systemd-based Linux distribution
- Python 3
- `iproute2`
- Connection to the DEFA VLAN
- Routed access from the relay to the Home Assistant VLAN
- Home Assistant with the DEFA Balancer integration
- Network interface named `eth0`, unless the service is adjusted

This installation runs in a dedicated Proxmox LXC container.

An unprivileged LXC container is recommended when compatible with the local
Proxmox configuration.

## Installation

Clone the repository:

```bash
cd /root
git clone https://github.com/swepan/ha-defa-relay.git
cd ha-defa-relay
```

Install the required packages:

```bash
apt update
apt install -y python3 iproute2
```

Create the active configuration:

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

Display the available interfaces and addresses:

```bash
ip -br -4 addr
```

The current service waits until this address is available on `eth0`:

```text
192.168.40.111
```

If the interface is not named `eth0`, or the relay uses another IP address,
update `ExecStartPre` in `defa-relay.service`.

Current check:

```ini
ExecStartPre=/bin/sh -c 'until ip -4 addr show dev eth0 | grep -q "192.168.40.111/"; do sleep 2; done'
```

## Install the systemd service

Validate the service file:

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
network-interface information through the Linux Netlink interface.

Do not remove `AF_NETLINK` while the service uses the current `ip` command.
Without it, the service remains in `activating (start-pre)` and reports:

```text
Cannot open netlink socket: Address family not supported by protocol
```

## File permissions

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

## Check service status

```bash
systemctl status defa-relay.service --no-pager -l
```

A working service should show:

```text
Active: active (running)
```

The startup check should show:

```text
ExecStartPre=... status=0/SUCCESS
```

## View logs

Show the latest 20 entries:

```bash
journalctl -u defa-relay.service -n 20 --no-pager
```

Show entries from the current boot:

```bash
journalctl -u defa-relay.service -b --no-pager
```

Follow new messages:

```bash
journalctl -u defa-relay.service -f
```

Exit the live log with `Ctrl+C`.

Normal startup messages look like:

```text
Joined multicast group 234.222.250.1:57082 through interface 192.168.40.111
Forwarding packets from 234.222.250.1:57082 to 192.168.59.111:57082
```

The service does not necessarily log every forwarded packet. A quiet live log
does not mean that the service has stopped.

## Restart the service

```bash
systemctl restart defa-relay.service
systemctl status defa-relay.service --no-pager -l
```

## Stop the service

```bash
systemctl stop defa-relay.service
```

## Confirm the running process

```bash
ps -ef | grep '[d]efa_relay.py'
```

## Validate systemd security settings

```bash
systemd-analyze security defa-relay.service
```

The security score is informational. Do not enable restrictions that prevent
the required multicast listener, unicast forwarding, or interface check.

## Update an existing installation

Pull the latest repository changes:

```bash
cd /root/ha-defa-relay
git pull
```

Install an updated service file:

```bash
install -o root -g root -m 0644 \
  /root/ha-defa-relay/defa-relay.service \
  /etc/systemd/system/defa-relay.service

systemd-analyze verify /etc/systemd/system/defa-relay.service
systemctl daemon-reload
systemctl restart defa-relay.service
systemctl status defa-relay.service --no-pager -l
```

The local `defa.cfg` is not replaced by `git pull` because it is excluded from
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

Review the staged content:

```bash
git diff --cached
```

Commit and push:

```bash
git commit -m "Update DEFA relay"
git push
```

## Security notes

- The active `defa.cfg` is excluded from Git.
- Do not commit passwords, tokens, API keys, or credentials.
- Review `git status` and `git diff --cached` before every commit.
- Restrict SSH access to the management network.
- Use the Proxmox firewall to limit unnecessary container traffic.
- Keep the LXC container and Proxmox host updated.
- Use an unprivileged LXC container when compatible with the installation.
- Back up the container through Proxmox.

## Troubleshooting

### Service remains in `activating (start-pre)`

Check the interface and address:

```bash
ip -br -4 addr
```

Check the startup command:

```bash
grep '^ExecStartPre=' /etc/systemd/system/defa-relay.service
```

Make sure:

- The interface is named `eth0`.
- `192.168.40.111` is assigned to the interface.
- `AF_NETLINK` is included in `RestrictAddressFamilies`.

### Netlink address-family error

If the log contains:

```text
Cannot open netlink socket: Address family not supported by protocol
```

confirm the service includes:

```ini
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
```

Then reload and restart:

```bash
systemctl daemon-reload
systemctl restart defa-relay.service
```

### Service runs but Home Assistant receives no data

Check:

1. The relay has joined multicast group `234.222.250.1`.
2. The DEFA VLAN permits the relay to receive multicast UDP port `57082`.
3. The relay can route to `192.168.59.111`.
4. Firewall rules allow UDP port `57082` toward Home Assistant.
5. The configured packet length matches the DEFA packets.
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

## License

No license has currently been specified. Add a license file before encouraging
third-party redistribution or modification.
