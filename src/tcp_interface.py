from abc import ABC, abstractmethod


class TCPTransportInterface(ABC):
    @property
    @abstractmethod
    def host(self):
        pass

    @property
    @abstractmethod
    def port(self):
        pass

    @abstractmethod
    def set_auto_reconnect(self, enabled):
        pass
