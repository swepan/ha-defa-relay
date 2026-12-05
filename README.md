# DEFA Balancer Relay for Home Assistant

Python service that receives DEFA Balancer multicast packets and forwards them as unicast packets to Home Assistant.

## Why this is needed

The DEFA Balancer relay and Home Assistant are on different VLANs. The Home Assistant DEFA Balancer integration depends on multicast traffic, which is not normally routed between VLANs.

This service listens for DEFA multicast traffic on the relay VLAN and forwards it to Home Assistant as unicast traffic.

## Network flow

```text
DEFA multicast 234.222.250.1:57082
                 |
                 v
Relay 192.168.40.111
                 |
                 | UDP 57082 through inter-VLAN firewall
                 v
Home Assistant 192.168.59.111
```

Required firewall rule:

```text
Source:      192.168.40.111
Destination: 192.168.59.111
Protocol:    UDP
Port:        57082
Action:      Allow
```

## Installation

Clone the repository:

```bash
cd /root
git clone https://github.com/swepan/ha-defa-relay.git
cd /root/ha-defa-relay
```

Install requirements:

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

Adjust the IP addresses for the local network.

## Install the service

```bash
systemd-analyze verify /root/ha-defa-relay/defa-relay.service

install -o root -g root -m 0644 \
  /root/ha-defa-relay/defa-relay.service \
  /etc/systemd/system/defa-relay.service

systemctl daemon-reload
systemctl enable --now defa-relay.service
```

Check the service:

```bash
systemctl status defa-relay.service --no-pager -l
```

A working relay should log:

```text
Joined multicast group 234.222.250.1:57082 through interface 192.168.40.111
Forwarding packets from 234.222.250.1:57082 to 192.168.59.111:57082
```

## Logs

Show recent messages:

```bash
journalctl -u defa-relay.service -n 20 --no-pager
```

Follow new messages:

```bash
journalctl -u defa-relay.service -f
```

## Update

```bash
cd /root/ha-defa-relay
git pull

install -o root -g root -m 0644 \
  defa-relay.service \
  /etc/systemd/system/defa-relay.service

systemctl daemon-reload
systemctl restart defa-relay.service
```

## Notes

- The active `defa.cfg` is excluded from Git.
- Do not commit passwords, tokens, or other credentials.
- The systemd service includes moderate hardening for a dedicated Proxmox LXC container.
- `AF_NETLINK` is required by the service startup check that uses the `ip` command.
