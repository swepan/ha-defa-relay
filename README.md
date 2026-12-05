# DEFA Balancer Relay for Home Assistant

A Python service that receives multicast packets from a DEFA Balancer network
and forwards them as unicast packets to Home Assistant.

## Files

- `defa_relay.py` - Python relay program
- `defa-relay.service` - systemd service
- `defa.cfg.example` - Example configuration
- `defa.cfg` - Active local configuration, excluded from Git

## Installation

Clone the repository:

```bash
cd /root
git clone https://github.com/swepan/ha-defa-relay.git
cd ha-defa-relay
```

Create the active configuration:

```bash
cp defa.cfg.example defa.cfg
nano defa.cfg
```

The configuration contains:

```ini
DEFA_MULTICAST_GROUP=234.222.250.1
DEFA_MULTICAST_PORT=57082
DEFA_INTERFACE_IP=192.168.40.111
HOME_ASSISTANT_IP=192.168.59.111
EXPECTED_PACKET_LENGTH=54
DEFA_PACKET_TIMEOUT=10
```

Change the IP addresses to match the local network.

## Install the service

```bash
cp defa-relay.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now defa-relay.service
```

## Check service status

```bash
systemctl status defa-relay.service
```

## View live logs

```bash
journalctl -u defa-relay.service -f
```

Exit the log with `Ctrl+C`.

## Restart the service

```bash
systemctl restart defa-relay.service
```

## Important

The service waits for `192.168.40.111` to be assigned to `eth0`.

If the DEFA interface address or interface name changes, update this line in
`defa-relay.service`:

```ini
ExecStartPre=/bin/sh -c 'until ip -4 addr show dev eth0 | grep -q "192.168.40.111/"; do sleep 2; done'
```

The active `defa.cfg` is excluded from Git. Do not commit credentials, passwords,
API keys, or other private information.
