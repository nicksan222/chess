# NetworkManager alone configures the network. This setting would have systemd
# configure Ethernet as well.
PACKAGECONFIG:remove = "dhcp-ethernet"
