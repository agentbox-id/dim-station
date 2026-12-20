"""Check the Magpie relay using disposable, non-sensitive test data."""
import argparse
import base64
import json
import secrets
import socket
import time
from contextlib import contextmanager

from magpie_bridge import BridgePacketFactory, Command

factory = BridgePacketFactory()


def exchange(sock, request, receiver, stage):
    for attempt in range(4):
        sock.send(request)
        try:
            return factory.parse(data=receiver.recv(4096))
        except socket.timeout:
            if attempt == 3:
                raise TimeoutError(f"{stage} timed out after four attempts")
            print(f"Retry {stage}: {attempt + 1}")


def body(**values):
    return json.dumps(dict(time=time.time(), **values)).encode()


class Client:
    def __init__(self, sock):
        self.sock = sock
        syn = exchange(sock, factory.syn(body(pad="x" * 512)).pack(), sock, "SYN")
        if syn.command != Command.SYN_ACK or not syn.target:
            raise ValueError("expected SYN_ACK with a bridge ID")
        info = json.loads(syn.payload)
        self.bid = syn.target
        self.secret = base64.b64decode(info["secret"])
        ack = body(secret=info["secret"], token=info["token"], pad="x" * 512)
        for attempt in range(2):
            self.sock.send(factory.ack(ack, source=self.bid).pack())
            time.sleep(0.3)
            try:
                self.request(factory.ping(body(), source=self.bid), Command.PONG, "PING")
                break
            except TimeoutError:
                if attempt:
                    raise
                print("Retry ACK")

    def send(self, packet):
        self.sock.send(packet.sign(self.secret).pack())

    def request(self, outgoing, command, stage, receiver=None):
        peer = receiver or self
        packet = exchange(self.sock, outgoing.sign(self.secret).pack(), peer.sock, stage)
        if (packet.command != command or packet.target != peer.bid
                or not packet.verify(secret=peer.secret)):
            raise ValueError("unexpected or invalid response")
        return packet

    def accept(self, other):
        self.request(factory.acpt(body(sources=[other.bid]), source=self.bid),
                     Command.DONE, "ACPT")

    def transfer(self, other):
        payload = secrets.token_bytes(32)
        data = factory.data(payload, source=self.bid, target=other.bid, sn=1)
        msg = self.request(data, Command.EMPTY, "DATA", other)
        if msg.source != self.bid or msg.sn != 1 or msg.payload != payload:
            raise ValueError("incorrect relay delivery")
        receipt = other.request(factory.copy(b"ok", packet=msg), Command.COPY, "COPY", self)
        if receipt.source != other.bid or receipt.sn != msg.sn or receipt.payload != b"ok":
            raise ValueError("incorrect receipt")


@contextmanager
def client(host):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(0.5 if host == "127.0.0.1" else 1.5)
        sock.connect((host, 9527))
        peer = Client(sock)
        try:
            yield peer
        finally:
            peer.send(factory.fin(body(), source=peer.bid))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("host")
    parser.add_argument("--heartbeat", action="store_true")
    args = parser.parse_args()
    with client(args.host) as first:
        print("UDP handshake and signed heartbeat OK")
        if not args.heartbeat:
            with client(args.host) as second:
                first.accept(second)
                second.accept(first)
                first.transfer(second)
                second.transfer(first)
                print("Bidirectional relay and COPY receipts OK")


if __name__ == "__main__":
    main()
