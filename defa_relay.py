#!/usr/bin/env python3

import logging
import os
import signal
import socket
import struct
import sys
import time


MULTICAST_GROUP = os.environ.get(
    "DEFA_MULTICAST_GROUP",
    "234.222.250.1",
)

MULTICAST_PORT = int(
    os.environ.get(
        "DEFA_MULTICAST_PORT",
        "57082",
    )
)

HOME_ASSISTANT_IP = os.environ.get(
    "HOME_ASSISTANT_IP",
    "",
)

DEFA_INTERFACE_IP = os.environ.get(
    "DEFA_INTERFACE_IP",
    "192.168.40.111",
)

EXPECTED_PACKET_LENGTH = int(
    os.environ.get(
        "EXPECTED_PACKET_LENGTH",
        "54",
    )
)

PACKET_TIMEOUT = int(
    os.environ.get(
        "DEFA_PACKET_TIMEOUT",
        "10",
    )
)

running = True

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("defa-relay")


def stop_service(signum, frame):
    global running
    del signum, frame
    running = False


def create_listener():
    listener = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
        socket.IPPROTO_UDP,
    )

    listener.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1,
    )

    listener.bind(
        ("0.0.0.0", MULTICAST_PORT)
    )

    membership = struct.pack(
        "=4s4s",
        socket.inet_aton(MULTICAST_GROUP),
        socket.inet_aton(DEFA_INTERFACE_IP),
    )

    listener.setsockopt(
        socket.IPPROTO_IP,
        socket.IP_ADD_MEMBERSHIP,
        membership,
    )

    listener.settimeout(1.0)

    logger.info(
        "Joined multicast group %s:%s through interface %s",
        MULTICAST_GROUP,
        MULTICAST_PORT,
        DEFA_INTERFACE_IP,
    )

    return listener


def close_listener(listener):
    if listener is None:
        return

    membership = struct.pack(
        "=4s4s",
        socket.inet_aton(MULTICAST_GROUP),
        socket.inet_aton(DEFA_INTERFACE_IP),
    )

    try:
        listener.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_DROP_MEMBERSHIP,
            membership,
        )
    except OSError:
        pass

    try:
        listener.close()
    except OSError:
        pass


def main():
    if not HOME_ASSISTANT_IP:
        logger.error(
            "HOME_ASSISTANT_IP is not configured"
        )
        return 1

    signal.signal(signal.SIGTERM, stop_service)
    signal.signal(signal.SIGINT, stop_service)

    listener = create_listener()

    forwarder = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
        socket.IPPROTO_UDP,
    )

    # Make the forwarding source address deterministic.
    forwarder.bind((DEFA_INTERFACE_IP, 0))

    logger.info(
        "Forwarding packets from %s:%s to %s:%s",
        MULTICAST_GROUP,
        MULTICAST_PORT,
        HOME_ASSISTANT_IP,
        MULTICAST_PORT,
    )

    last_packet = time.monotonic()

    while running:
        try:
            data, sender = listener.recvfrom(65535)

        except socket.timeout:
            silent_for = time.monotonic() - last_packet

            if silent_for >= PACKET_TIMEOUT:
                logger.warning(
                    "No DEFA packets received for %.1f seconds; "
                    "recreating multicast listener",
                    silent_for,
                )

                close_listener(listener)

                try:
                    listener = create_listener()
                    last_packet = time.monotonic()

                except OSError as error:
                    logger.exception(
                        "Could not recreate multicast listener: %s",
                        error,
                    )

                    listener = None
                    time.sleep(5)

                    try:
                        listener = create_listener()
                        last_packet = time.monotonic()

                    except OSError as retry_error:
                        logger.exception(
                            "Multicast listener retry failed: %s",
                            retry_error,
                        )
                        time.sleep(5)

            continue

        except OSError as error:
            if running:
                logger.exception(
                    "Socket receive failed: %s",
                    error,
                )

            close_listener(listener)
            time.sleep(2)

            if running:
                try:
                    listener = create_listener()
                    last_packet = time.monotonic()
                except OSError:
                    logger.exception(
                        "Could not recover multicast listener"
                    )
                    time.sleep(5)

            continue

        last_packet = time.monotonic()

        if len(data) != EXPECTED_PACKET_LENGTH:
            logger.warning(
                "Ignoring packet from %s:%s with length %s; expected %s",
                sender[0],
                sender[1],
                len(data),
                EXPECTED_PACKET_LENGTH,
            )
            continue

        try:
            forwarder.sendto(
                data,
                (
                    HOME_ASSISTANT_IP,
                    MULTICAST_PORT,
                ),
            )

        except OSError as error:
            logger.exception(
                "Forwarding to %s:%s failed: %s",
                HOME_ASSISTANT_IP,
                MULTICAST_PORT,
                error,
            )
            continue

        logger.debug(
            "Forwarded %s-byte packet from %s:%s",
            len(data),
            sender[0],
            sender[1],
        )

    close_listener(listener)
    forwarder.close()

    logger.info("DEFA relay stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
