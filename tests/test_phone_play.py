"""Exercise the optional single-device adapter with in-memory HTTP and DNS."""
from contextlib import redirect_stderr
from io import BytesIO, StringIO
from ipaddress import IPv4Address
import socketserver
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from scripts import phone_play as phone

MAC = "192.168.72.10"
PHONE = "192.168.72.11"
OTHER = "192.168.72.12"
INTERFACES = f"""lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
    inet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
    inet {MAC} netmask 0xffffff00 broadcast 192.168.72.255
    status: active
utun2: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
    inet 10.0.0.1 netmask 0xffffff00
    status: active
"""
SERVICE = phone.emulator_dns.SERVICE


class PhonePlay(unittest.TestCase):
    def setUp(self):
        self.config = SimpleNamespace(mac=MAC, phone=PHONE)
        # No test may connect, bind, execute ifconfig or use live saves.
        self.enterContext(patch("socket.socket", side_effect=AssertionError("socket")))
        self.ifconfig = self.enterContext(patch.object(phone.subprocess, "run"))
        self.ifconfig.return_value = SimpleNamespace(stdout=INTERFACES)
        self.send = self.enterContext(patch.object(phone.relay, "upstream"))
        self.send.return_value = (200, {}, b"ok")

    def http(self, method, path, *, peer=PHONE, host=MAC, headers="", body=b""):
        message = f"{method} {path} HTTP/1.1\r\nHost: {host}\r\n{headers}\r\n".encode() + body
        client, result = Mock(), BytesIO()
        client.makefile.return_value = BytesIO(message)
        client.sendall.side_effect = result.write
        with redirect_stderr(StringIO()) as log:
            phone.GameHandler(client, (peer, 18080), self.config)
        self.assertEqual(log.getvalue(), "")
        return result.getvalue()

    def test_fixed_local_bind_and_peer_filtering(self):
        phone.validate(MAC, PHONE, INTERFACES)
        for server, implementation, port in ((phone.HTTP, socketserver.TCPServer, 80),
                                             (phone.DNS, socketserver.UDPServer, 53)):
            with patch.object(implementation, "__init__", return_value=None) as start:
                listener = server(MAC, PHONE)
                start.assert_called_once_with((MAC, port), server.handler)
                self.assertTrue(listener.verify_request(None, (PHONE, 4000)))
                self.assertFalse(listener.verify_request(None, (OTHER, 4000)))

    def test_only_distinct_hosts_on_the_physical_subnet(self):
        for value in ("0.0.0.0", "127.0.0.1", "169.254.1.1", "224.1.1.1", "8.8.8.8",
                      "100.64.0.1", "192.168.72.0", "192.168.72.255", "192.168.71.11",
                      "localhost", "::1", "::ffff:192.168.72.11", "*", MAC):
            with self.subTest(value=value), self.assertRaises(ValueError):
                phone.validate(MAC, value, INTERFACES)
        for address in (OTHER, "10.0.0.1", "0.0.0.0", "127.0.0.1", "8.8.8.8"):
            with self.assertRaises(ValueError):
                phone.validate(address, PHONE, INTERFACES)
        with self.assertRaises(ValueError):
            phone.validate(MAC, PHONE, INTERFACES.replace("status: active", "status: inactive"))
        with self.assertRaises(ValueError):
            phone.validate(MAC, PHONE, INTERFACES + f"    inet {PHONE} netmask 0xffffff00\n")

    def test_manual_arguments_and_matching_server_required_before_listening(self):
        full = ["--mac-ip", MAC, "--phone-ip", PHONE]
        with redirect_stderr(StringIO()) as log:
            for args in ([], full[:2], full[2:], ["--mac-ip", "0.0.0.0", "--phone-ip", PHONE]):
                with self.assertRaises(SystemExit):
                    phone.main(args)
            self.send.assert_not_called()
            self.send.side_effect = [(200, {}, b"0"), (200, {}, phone.relay.PUBLIC)]
            with self.assertRaises(SystemExit):
                phone.main(full)
        self.assertNotIn(PHONE, log.getvalue())
        self.assertNotIn(MAC, log.getvalue())
        self.send.side_effect = [(200, {}, b"0"), (200, {}, phone.endpoint(MAC)), (200, {}, b"1")]
        phone.preflight(MAC)
        self.assertTrue(all(phone.relay.allowed(*call.args) for call in self.send.call_args_list))

    def test_post_and_response_cookies_bytes_and_method_are_preserved(self):
        body = b"payload=opaque%2F+%3D%3D"
        headers = (f"Content-Length: {len(body)}\r\nCookie: IREUD=test; Path=/; HttpOnly\r\n"
                   "Content-Type: application/x-www-form-urlencoded\r\n"
                   "Authorization: ignored\r\nX-Admin-Token: ignored\r\nX-Device-UID: ignored\r\n")
        data = b"encrypted-reply\x00\xffhttp://10.0.2.2:8080/patch/"
        self.send.return_value = (200, {"Set-Cookie": "IREUD=next; Path=/", "X-Private": "hidden"}, data)
        response = self.http("POST", "/patch/", headers=headers, body=body)
        self.send.assert_called_once_with("POST", "/patch/", body, {
            "Cookie": "IREUD=test; Path=/; HttpOnly", "Content-Type": "application/x-www-form-urlencoded"})
        head, payload = response.split(b"\r\n\r\n")
        self.assertEqual(payload, data)
        self.assertIn(b"Set-Cookie: IREUD=next; Path=/", head)
        self.assertNotIn(b"hidden", head)

    def test_boot_version_and_251_assets(self):
        self.send.return_value = (200, {}, b"0")
        self.assertTrue(self.http("GET", phone.relay.BOOT, host=phone.SERVICE).endswith(b"\r\n\r\n0"))
        version = b"http://192.168.72.10/patch/"
        self.send.return_value = (200, {}, version)
        self.assertTrue(self.http("GET", phone.relay.VERSION, host=phone.SERVICE + ":80").endswith(version))
        self.send.return_value = (200, {}, b"")
        head = self.http("HEAD", phone.relay.VERSION, host=phone.SERVICE)
        self.assertIn(f"Content-Length: {len(version)}\r\n".encode(), head)
        self.assertTrue(head.endswith(b"\r\n\r\n"))
        self.send.return_value = (200, {}, phone.relay.PUBLIC)
        self.assertIn(b"502", self.http("GET", phone.relay.VERSION, host=phone.SERVICE).splitlines()[0])
        self.send.return_value = (206, {"Content-Range": "bytes 0-4/100"}, b"Unity")
        asset = "/patch/Android/251/1/defaultdata.10birds"
        data = self.http("GET", asset, headers="Range: bytes=0-4\r\n")
        self.send.assert_called_with("GET", asset, b"", {"Range": "bytes=0-4"})
        self.assertTrue(data.endswith(b"\r\n\r\nUnity"))

    def test_unapproved_peers_paths_forwarding_and_bad_bodies_never_reach_upstream(self):
        self.assertEqual(self.http("POST", "/patch/", peer=OTHER), b"")
        for path in ("/", "/healthz", "/admin", "/local-shop", "/patch/Android/250/1/localize.en",
                     "/patch/Android/251/../admin", "http://example.net/", "/patch/?dest=1"):
            for method in ("GET", "POST"):
                self.http(method, path)
        for method in ("CONNECT", "PUT", "DELETE", "TRACE"):
            self.http(method, "/patch/")
        self.http("POST", "//patch/")
        self.http("POST", "/patch/", host=OTHER)
        for header in ("Forwarded: for=test", "X-Forwarded-For: test", "Proxy-Connection: keep-alive",
                       "Host: other", "Transfer-Encoding: chunked", "Content-Length: 2000000",
                       "Content-Length: 8", "Content-Length: -1", "Content-Length: 0\r\nContent-Length: 1"):
            self.http("POST", "/patch/", headers=header + "\r\n")
        self.send.assert_not_called()

    def test_one_dns_record_only_and_no_resolution_or_logging(self):
        def query(qname, qtype=1):
            return struct.pack("!6H", 42, 256, 1, 0, 0, 0) + qname + struct.pack("!HH", qtype, 1)

        def reply(packet, peer=PHONE):
            udp = Mock()
            phone.DNSHandler((packet, udp), (peer, 4000), self.config)
            if udp.sendto.called:
                response, target = udp.sendto.call_args.args
                self.assertEqual(target, (PHONE, 4000))
                return response

        for packet in (query(SERVICE), query(SERVICE.upper())):
            actual = reply(packet)
            self.assertEqual(actual, phone.emulator_dns.answer(packet)[:-4] + IPv4Address(MAC).packed)
        for packet in (query(SERVICE, 28), query(b"\x07example\x03net\x00"), query(b"\x02xx\x00", 15)):
            self.assertEqual(reply(packet), phone.emulator_dns.answer(packet))
        self.assertIsNone(reply(query(SERVICE), OTHER))
        self.assertIsNone(reply(query(SERVICE) + bytes(1232)))
        self.assertIsNone(reply(b"bad"))
        self.send.assert_not_called()
