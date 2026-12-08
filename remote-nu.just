set shell := ["sh", "-cu"]

_default:
    @just --choose

# Connect to dev2 server via SSH with X11 forwarding.
[group('ssh')]
dev2-server:
    LANG=en_US.UTF-8 TERM=xterm-256color ssh -Y vimkim@192.168.4.2

# Connect to dev2 container 1 via SSH with X11 forwarding.
[group('ssh')]
dev2-container-1:
    LANG=en_US.UTF-8 TERM=xterm-256color ssh -Y vimkim@192.168.4.151

# Connect to dev2 container 2 via SSH with X11 forwarding.
[group('ssh')]
dev2-container-2:
    LANG=en_US.UTF-8 TERM=xterm-256color ssh -Y vimkim@192.168.4.152

# Connect to dev2 container 9 via SSH with X11 forwarding.
[group('ssh')]
dev2-container-9:
    LANG=en_US.UTF-8 TERM=xterm-256color ssh -Y vimkim@192.168.4.159

# Connect to iusefedorabtw via SSH with X11 forwarding.
[group('ssh')]
iusefedorabtw:
    LANG=en_US.UTF-8 TERM=xterm-256color ssh -Y iusefedorabtw

# Connect to the CUBRID VPN via openfortivpn.
[group('vpn')]
vpn:
    sudo openfortivpn cubrid1.fortiddns.com:10443 --username=

# Mount dev2-server:toast-ppt to ~/dev2-mount via sshfs.
[group('sshfs')]
dev2-server-mount:
    sshfs vimkim@dev2-server:toast-ppt ~/dev2-mount -o reconnect,ServerAliveInterval=15,ServerAliveCountMax=3,cache=no

# Unmount ~/dev2-mount.
[group('sshfs')]
dev2-server-unmount:
    umount ~/dev2-mount

# List active sshfs mounts.
[group('sshfs')]
sshfs-list:
    findmnt -t fuse.sshfs

# Open SSH local port forward (9001) to dev2-server for trace_processor.
[group('tunnel')]
uftrace-trace_processor-tunnel:
    ssh -L 9001:127.0.0.1:9001 vimkim@dev2-server
