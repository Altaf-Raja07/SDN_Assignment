from pox.core import core
from pox.openflow import *
import pox.openflow.libopenflow_01 as of
from pox.lib.packet.arp import arp
from pox.lib.packet.ipv4 import ipv4
from pox.lib.packet.ethernet import ethernet
from pox.lib.addresses import EthAddr, IPAddr

import random

log = core.getLogger()


class SimpleLoadBalancer(object):

    def __init__(self, service_ip, server_ips=[]):
        core.openflow.addListeners(self)

        # Public/service IP of the load balancer
        self.service_ip = service_ip

        # List of real server IP addresses
        self.server_ips = server_ips

        # Fake MAC address of the load balancer
        self.lb_mac = EthAddr("0A:00:00:00:00:01")

        # Server information
        # server IP -> MAC address
        self.server_macs = {}

        # server IP -> switch port
        self.server_ports = {}

        # Client information
        # client IP -> MAC address
        self.client_macs = {}

        # client IP -> switch port
        self.client_ports = {}

        # client IP -> selected server IP
        self.client_to_server = {}

        log.info("Simple Load Balancer initialized")
        log.info("Service IP: %s" % self.service_ip)
        log.info("Servers: %s" % self.server_ips)


    def _handle_ConnectionUp(self, event):
        self.connection = event.connection

        log.info("Switch connected to Simple Load Balancer")

        # Ask every server for its MAC address
        for server_ip in self.server_ips:
            self.send_proxied_arp_request(
                self.connection,
                server_ip
            )


    def update_lb_mapping(self, client_ip):
        """
        Select a random server for the client.
        """

        if client_ip not in self.client_to_server:
            selected_server = random.choice(self.server_ips)

            self.client_to_server[client_ip] = selected_server

            log.info(
                "Client %s assigned to server %s"
                % (client_ip, selected_server)
            )

        return self.client_to_server[client_ip]


    def send_proxied_arp_reply(
            self, packet, connection, outport, requested_mac):

        """
        Send a proxy ARP reply to the client/server.
        """

        a = packet.find('arp')

        if a is None:
            return

        reply = arp()

        reply.hwtype = arp.HW_TYPE_ETHERNET
        reply.prototype = arp.PROTO_TYPE_IP
        reply.hwlen = 6
        reply.protolen = 4
        reply.opcode = arp.REPLY

        # Fake/load-balancer MAC
        reply.hwsrc = requested_mac

        # MAC of the original requester
        reply.hwdst = a.hwsrc

        # IP being requested
        reply.protosrc = a.protodst

        # IP of the requester
        reply.protodst = a.protosrc

        eth = ethernet()

        eth.type = ethernet.ARP_TYPE
        eth.src = requested_mac
        eth.dst = a.hwsrc
        eth.payload = reply

        msg = of.ofp_packet_out()

        msg.data = eth.pack()

        msg.actions.append(
            of.ofp_action_output(
                port=outport
            )
        )

        connection.send(msg)


    def send_proxied_arp_request(self, connection, ip):

        """
        Send an ARP request to discover a server's MAC address.
        """

        request = arp()

        request.hwtype = arp.HW_TYPE_ETHERNET
        request.prototype = arp.PROTO_TYPE_IP
        request.hwlen = 6
        request.protolen = 4
        request.opcode = arp.REQUEST

        request.hwsrc = self.lb_mac
        request.hwdst = EthAddr("00:00:00:00:00:00")

        # Use the service IP as the sender IP
        request.protosrc = self.service_ip

        # Server IP we want to discover
        request.protodst = ip

        eth = ethernet()

        eth.type = ethernet.ARP_TYPE
        eth.src = self.lb_mac
        eth.dst = EthAddr("ff:ff:ff:ff:ff:ff")
        eth.payload = request

        msg = of.ofp_packet_out()

        msg.data = eth.pack()

        msg.actions.append(
            of.ofp_action_output(
                port=of.OFPP_FLOOD
            )
        )

        connection.send(msg)

        log.info(
            "Sent ARP request for server %s"
            % ip
        )


    def install_flow_rule_client_to_server(
            self,
            connection,
            outport,
            client_ip,
            server_ip,
            buffer_id=of.NO_BUFFER):

        """
        Client -> Server flow.

        Match:
            client IP -> service IP

        Rewrite:
            source MAC      -> load balancer MAC
            destination MAC -> server MAC
            destination IP  -> server IP
        """

        msg = of.ofp_flow_mod()

        # Required by assignment
        msg.idle_timeout = 10
        msg.hard_timeout = 0
        msg.priority = 10

        # Match IPv4 packets
        msg.match.dl_type = ethernet.IP_TYPE

        # Match client IP
        msg.match.nw_src = client_ip

        # Match public/service IP
        msg.match.nw_dst = self.service_ip

        # Change source MAC to load balancer MAC
        msg.actions.append(
            of.ofp_action_dl_addr(
                of.OFPAT_SET_DL_SRC,
                self.lb_mac
            )
        )

        # Change destination MAC to server MAC
        server_mac = self.server_macs.get(server_ip)

        if server_mac is not None:
            msg.actions.append(
                of.ofp_action_dl_addr(
                    of.OFPAT_SET_DL_DST,
                    server_mac
                )
            )
        else:
            log.warning("Server %s MAC unknown, cannot install flow" % server_ip)
            return

        # Change destination IP to real server IP
        msg.actions.append(
            of.ofp_action_nw_addr(
                of.OFPAT_SET_NW_DST,
                server_ip
            )
        )

        # Send packet to server port
        msg.actions.append(
            of.ofp_action_output(
                port=outport
            )
        )

        msg.buffer_id = buffer_id

        connection.send(msg)

        log.info(
            "Installed client %s -> server %s flow"
            % (client_ip, server_ip)
        )


    def install_flow_rule_server_to_client(
            self,
            connection,
            outport,
            server_ip,
            client_ip,
            buffer_id=of.NO_BUFFER):

        """
        Server -> Client flow.

        Match:
            server IP -> client IP

        Rewrite:
            source MAC      -> load balancer MAC
            destination MAC -> client MAC
            source IP       -> service IP
        """

        msg = of.ofp_flow_mod()

        # Required by assignment
        msg.idle_timeout = 10
        msg.hard_timeout = 0
        msg.priority = 10

        # Match IPv4 packets
        msg.match.dl_type = ethernet.IP_TYPE

        # Match server IP
        msg.match.nw_src = server_ip

        # Match client IP
        msg.match.nw_dst = client_ip

        # Change source MAC to load balancer MAC
        msg.actions.append(
            of.ofp_action_dl_addr(
                of.OFPAT_SET_DL_SRC,
                self.lb_mac
            )
        )

        # Change destination MAC to client MAC
        client_mac = self.client_macs.get(client_ip)

        if client_mac is not None:
            msg.actions.append(
                of.ofp_action_dl_addr(
                    of.OFPAT_SET_DL_DST,
                    client_mac
                )
            )
        else:
            log.warning("Client %s MAC unknown, cannot install reverse flow" % client_ip)
            return

        # Change source IP to public/service IP
        msg.actions.append(
            of.ofp_action_nw_addr(
                of.OFPAT_SET_NW_SRC,
                self.service_ip
            )
        )

        # Send packet to client port
        msg.actions.append(
            of.ofp_action_output(
                port=outport
            )
        )

        msg.buffer_id = buffer_id

        connection.send(msg)

        log.info(
            "Installed server %s -> client %s flow"
            % (server_ip, client_ip)
        )


    def _handle_PacketIn(self, event):

        packet = event.parsed
        connection = event.connection
        inport = event.port

        # -----------------------------------------------------
        # Silently ignore IPv6 and other non-required packet types
        # -----------------------------------------------------
        # 0x86DD = 34525 is IPv6; it is not required by the assignment
        # and should not flood the logs.
        if packet.type != packet.ARP_TYPE and packet.type != packet.IP_TYPE:
            # Ignore IPv6 / LLDP / other ethertypes
            log.debug("Ignoring packet type: %s" % packet.type)
            return

        # -----------------------------------------------------
        # ARP PACKETS
        # -----------------------------------------------------

        if packet.type == packet.ARP_TYPE:

            a = packet.find('arp')

            if a is None:
                return


            # -------------------------------------------------
            # CLIENT ASKING FOR SERVICE IP
            # -------------------------------------------------

            if (
                a.opcode == arp.REQUEST and
                a.protodst == self.service_ip
            ):

                client_ip = a.protosrc

                # Remember client MAC and port
                self.client_macs[client_ip] = a.hwsrc
                self.client_ports[client_ip] = inport

                log.info(
                    "Learned client %s MAC %s on port %s"
                    % (
                        client_ip,
                        a.hwsrc,
                        inport
                    )
                )

                # Tell client that service IP belongs
                # to load balancer MAC
                self.send_proxied_arp_reply(
                    packet,
                    connection,
                    inport,
                    self.lb_mac
                )

                return


            # -------------------------------------------------
            # SERVER ASKING FOR CLIENT MAC
            # -------------------------------------------------

            if (
                a.opcode == arp.REQUEST and
                a.protodst in self.client_macs
            ):

                client_ip = a.protodst

                self.send_proxied_arp_reply(
                    packet,
                    connection,
                    inport,
                    self.lb_mac
                )

                log.info(
                    "Proxied ARP reply for client %s"
                    % client_ip
                )

                return


            # -------------------------------------------------
            # SERVER ARP REPLY
            # -------------------------------------------------

            if (
                a.opcode == arp.REPLY and
                a.protosrc in self.server_ips
            ):

                server_ip = a.protosrc

                # Store server MAC and switch port
                self.server_macs[server_ip] = a.hwsrc
                self.server_ports[server_ip] = inport

                log.info(
                    "Learned server %s MAC %s on port %s"
                    % (
                        server_ip,
                        a.hwsrc,
                        inport
                    )
                )

                return


        # -----------------------------------------------------
        # IP PACKETS
        # -----------------------------------------------------

        elif packet.type == packet.IP_TYPE:

            ip_packet = packet.find('ipv4')

            if ip_packet is None:
                return

            src_ip = ip_packet.srcip
            dst_ip = ip_packet.dstip


            # -------------------------------------------------
            # CLIENT -> SERVICE
            # -------------------------------------------------

            if (
                src_ip not in self.server_ips and
                dst_ip == self.service_ip
            ):

                client_ip = src_ip

                # Remember client's MAC and port
                self.client_macs[client_ip] = packet.src
                self.client_ports[client_ip] = inport

                # Select a server
                server_ip = self.update_lb_mapping(client_ip)

                # Make sure server MAC is known
                if server_ip not in self.server_macs:

                    log.info(
                        "Server %s MAC not learned yet"
                        % server_ip
                    )

                    # Ask again for server MAC
                    self.send_proxied_arp_request(
                        connection,
                        server_ip
                    )

                    return

                # Get server switch port
                server_port = self.server_ports[server_ip]

                # Install client -> server rule
                self.install_flow_rule_client_to_server(
                    connection,
                    server_port,
                    client_ip,
                    server_ip,
                    event.ofp.buffer_id
                )

                # Install reverse server -> client rule
                self.install_flow_rule_server_to_client(
                    connection,
                    self.client_ports[client_ip],
                    server_ip,
                    client_ip
                )

                return


            # -------------------------------------------------
            # SERVER -> CLIENT
            # -------------------------------------------------

            if (
                src_ip in self.server_ips and
                dst_ip in self.client_macs
            ):

                server_ip = src_ip
                client_ip = dst_ip

                client_port = self.client_ports[client_ip]

                self.install_flow_rule_server_to_client(
                    connection,
                    client_port,
                    server_ip,
                    client_ip,
                    event.ofp.buffer_id
                )

                return

        return


def launch(ip, servers):

    log.info(
        "Loading Simple Load Balancer module"
    )

    server_ips = servers.replace(",", " ").split()

    server_ips = [
        IPAddr(x)
        for x in server_ips
    ]

    service_ip = IPAddr(ip)

    core.registerNew(
        SimpleLoadBalancer,
        service_ip,
        server_ips
    )
