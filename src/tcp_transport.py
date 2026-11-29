import socket

if __name__ == "__main__":
    from tcp_interface import TCPTransportInterface
else:
    from .tcp_interface import TCPTransportInterface


class TCPTransportMixin(TCPTransportInterface):
    KEEP_ALIVE_MESSAGES = [
        b"IM2M",
    ]

    def _init_tcp_transport(self, host, port, tcp_connection_timeout):
        self._host = host
        self._port = port
        self._tcp_connection_timeout = tcp_connection_timeout
        self._tcp_socket = None

    @property
    def host(self):
        return self._host

    @property
    def port(self):
        return self._port

    def set_auto_reconnect(self, enabled):
        self._auto_reconnect = enabled

    def _open_tcp_connection(self):
        tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            tcp_socket.connect((self._host, self._port))
            timeout = self._tcp_connection_timeout if self._auto_reconnect else None
            tcp_socket.settimeout(timeout)
        except Exception:
            tcp_socket.close()
            raise
        self._tcp_socket = tcp_socket

    def _close_tcp_connection(self):
        tcp_socket = self._tcp_socket
        self._tcp_socket = None
        if tcp_socket is not None:
            tcp_socket.close()

    def _send_tcp(self, data):
        if self._tcp_socket is None:
            raise ConnectionError("TCP connection is not open")
        self._tcp_socket.sendall(data)

    def _recv_tcp(self, size=1024):
        if self._tcp_socket is None:
            raise ConnectionError("TCP connection is not open")
        data = self._tcp_socket.recv(size)
        if not data:
            raise ConnectionError("TCP peer closed the connection")
        return data
