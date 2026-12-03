#!/usr/bin/env python3
"""Start the four-VM talk demo. Host dependencies are listed in README.md."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shlex
import socket
import subprocess
import sys
import tarfile
import time
import urllib.request


ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".work"
PREFIX = "/opt/uhmi-lab"
IMAGE = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
VMS = range(1, 5)


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def ssh_args(vm):
    return [
        "ssh", "-i", str(WORK / "id_ed25519"),
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
        "-o", f"UserKnownHostsFile={json.dumps(str(WORK / 'known_hosts'), ensure_ascii=False)}",
        "-o", "StrictHostKeyChecking=accept-new",
        "-p", str(2220 + vm), "ubuntu@127.0.0.1",
    ]


def ssh(vm, command, **kwargs):
    return run(*ssh_args(vm), command, **kwargs)


def scp(vm, source, destination):
    # scp uses an uppercase -P for the same forwarded SSH port.
    args = ssh_args(vm)[1:-3]
    run("scp", *args, "-P", 2220 + vm, source,
        f"ubuntu@127.0.0.1:{destination}")


def prepare_sources():
    pins = json.loads((ROOT / "sources.json").read_text())
    for name, pin in pins.items():
        target = WORK / "sources" / name
        marker = WORK / f"{name}.prepared"
        if marker.exists():
            continue
        if not target.exists():
            run("git", "clone", "--quiet", "--no-checkout", pin["url"], target)
        run("git", "-C", target, "checkout", "--quiet", "--detach", "--force", pin["commit"])
        for patch in pin.get("patches", []):
            run("git", "-C", target, "apply", ROOT / "patches" / patch)
        marker.touch()

    def include(info):
        excluded = {".git", ".work", "__pycache__", ".validation", ".evidence"}
        return None if excluded.intersection(Path(info.name).parts) else info

    # The guests build the same pinned sources, including the current App copy.
    with tarfile.open(WORK / "guest-bundle.tar.gz", "w:gz") as archive:
        archive.add(WORK / "sources", arcname="sources", filter=include)
        for name in ("app", "guest", "config"):
            archive.add(ROOT / name, arcname=name, filter=include)


def prepare_disk(vm):
    folder = WORK / f"vm{vm}"
    folder.mkdir(exist_ok=True)
    disk = folder / "disk.qcow2"
    if not disk.exists():
        run("qemu-img", "create", "-f", "qcow2", "-F", "qcow2",
            "-b", WORK / "ubuntu.img", disk, "16G")
        known_hosts = WORK / "known_hosts"
        if known_hosts.exists():
            run("ssh-keygen", "-R", f"[127.0.0.1]:{2220 + vm}", "-f", known_hosts,
                stdout=subprocess.DEVNULL)

    public_key = (WORK / "id_ed25519.pub").read_text().strip()
    userdata = {
        "users": [{
            "name": "ubuntu", "shell": "/bin/bash",
            "groups": ["sudo", "video", "render", "input"],
            "sudo": "ALL=(ALL) NOPASSWD:ALL", "lock_passwd": True,
            "ssh_authorized_keys": [public_key],
        }],
        "write_files": [{
            "path": "/etc/hosts", "append": True,
            "content": "\n" + "".join(f"10.78.0.{10 + n} uhmi-vm{n}\n" for n in VMS),
        }],
    }
    network = {"version": 2, "ethernets": {
        "lan0": {
            "match": {"macaddress": f"52:54:00:79:00:{vm:02x}"},
            "set-name": "lan0", "addresses": [f"10.78.0.{10 + vm}/24"],
        },
        "wan0": {
            "match": {"macaddress": f"52:54:00:80:00:{vm:02x}"},
            "set-name": "wan0", "dhcp4": True,
        },
    }}
    # NoCloud accepts JSON as YAML after the cloud-config header.
    (folder / "user-data").write_text("#cloud-config\n" + json.dumps(userdata))
    (folder / "meta-data").write_text(
        f"instance-id: ossjp-vm{vm}\nlocal-hostname: uhmi-vm{vm}\n")
    (folder / "network-config").write_text(json.dumps(network))
    run("cloud-localds", f"--network-config={folder / 'network-config'}",
        folder / "seed.iso", folder / "user-data", folder / "meta-data")


def qemu_args(vm):
    folder = WORK / f"vm{vm}"
    args = [
        "qemu-system-x86_64", "-name", f"ossjp-vm{vm}",
        "-machine", "q35", "-accel", "kvm", "-cpu", "host",
        "-m", "1024" if vm <= 2 else "1536", "-smp", "2",
        "-drive", f"file={folder / 'disk.qcow2'},if=virtio,format=qcow2",
        "-drive", f"file={folder / 'seed.iso'},media=cdrom,readonly=on",
        # A private multicast LAN on loopback replaces host bridge/TAP setup.
        "-netdev", "socket,id=lan,mcast=230.78.0.1:44771,localaddr=127.0.0.1",
        "-device", f"virtio-net-pci,netdev=lan,mac=52:54:00:79:00:{vm:02x}",
        "-netdev", f"user,id=wan,hostfwd=tcp:127.0.0.1:{2220 + vm}-:22",
        "-device", f"virtio-net-pci,netdev=wan,mac=52:54:00:80:00:{vm:02x}",
        "-serial", f"file:{folder / 'serial.log'}",
        "-qmp", f"unix:{folder / 'qmp.sock'},server=on,wait=off",
        "-monitor", "none", "-pidfile", str(folder / "qemu.pid"),
        "-daemonize", "-vga", "none",
    ]
    if vm >= 3:
        args += [
            "-device", "virtio-vga-gl,xres=960,yres=540",
            "-device", "qemu-xhci", "-device", "usb-tablet", "-device", "usb-kbd",
            "-display", "gtk,gl=on",
        ]
    else:
        args += ["-display", "none"]
    return args


def install_guest(vm):
    print(f"VM{vm}: waiting for boot, then building guest software", flush=True)
    with (WORK / f"vm{vm}" / "setup.log").open("w") as log:
        # SSH becomes available after cloud-init creates the ubuntu account.
        for _ in range(180):
            result = subprocess.run(ssh_args(vm) + ["true"],
                                    stdout=log, stderr=log)
            if result.returncode == 0:
                break
            time.sleep(2)
        else:
            raise TimeoutError(f"VM{vm}: SSH did not start; see {log.name}")
        ssh(vm, "cloud-init status --wait", stdout=log, stderr=log)
        scp(vm, WORK / "guest-bundle.tar.gz", "/tmp/ossjp-bundle.tar.gz")
        ssh(vm, f"sudo mkdir -p {PREFIX}/source && "
            f"sudo tar xzf /tmp/ossjp-bundle.tar.gz -C {PREFIX}/source && "
            f"sudo bash {PREFIX}/source/guest/setup.sh {vm}", stdout=log, stderr=log)
    print(f"VM{vm}: installed", flush=True)


def transient(vm, unit, command):
    environment = [f"PATH={PREFIX}/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                   "XDG_RUNTIME_DIR=/run/user/1000"]
    if vm >= 3:
        environment += ["WAYLAND_DISPLAY=wayland-lab", "EGL_PLATFORM=wayland"]
    ssh(vm, shlex.join([
        "sudo", "systemd-run", "--collect", f"--unit={unit}",
        "--property=User=ubuntu", "--property=KillMode=control-group",
        *[f"--setenv={value}" for value in environment], "--", *command,
    ]))


def comm(tokens):
    return ssh(1, shlex.join([
        "env", f"UHMI_CONFIG_DIR={PREFIX}/config",
        f"VSDPATH={PREFIX}/config/virtual-screen-def.json",
        f"APP_LIST_DEF_PATH={PREFIX}/config/app-list-def.json",
        f"{PREFIX}/bin/uhmi-comm", "-c", *tokens,
    ]))


def wait_app(vm, name):
    # The socket is created before EGL. A reply means the App entered its loop.
    command = """
import json, socket, sys, time
for _ in range(60):
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(1)
            connection.connect(sys.argv[1])
            connection.sendall(b'{"command":"status"}\\n')
            reply = json.loads(connection.makefile().readline())
            if reply['ok']:
                break
    except (OSError, ValueError):
        time.sleep(0.5)
else:
    raise TimeoutError('App did not finish initialization')
"""
    ssh(vm, shlex.join(["python3", "-c", command, f"/run/user/1000/{name}.sock"]),
        timeout=100)


def start_runtime():
    for vm in (3, 4):
        ssh(vm, "sudo systemctl start uhmi-weston.service && "
            "timeout 60 sh -c 'until test -S /run/user/1000/wayland-lab; do sleep 0.2; done'")

    # The sender needs the actual VirGL capabilities exported by a receiver.
    # Both receivers use the same guest image, host GPU and software versions.
    capset = "/run/user/1000/ossjp.capset"
    transient(3, "ossjp-capset-renderer", [f"{PREFIX}/bin/rvgpu-renderer",
              "-b", "960x540@0,0", "-p", "36000", "-f", "0",
              "-B", "0x151923ff", "-c", capset])
    try:
        transient(1, "ossjp-capset-proxy", [f"{PREFIX}/bin/rvgpu-proxy",
                  "-c", f"{PREFIX}/config/virgl.capset.reference",
                  "-s", "480x360@0,0", "-n", "10.78.0.13:36000",
                  "-i", "ossjp-bootstrap"])
        ssh(3, f"timeout 60 sh -c 'until test -s {capset}; do sleep 0.2; done' && sleep 1")
        run("scp", *ssh_args(3)[1:-3], "-P", "2223",
            f"ubuntu@127.0.0.1:{capset}", WORK / "virgl.capset")
    finally:
        ssh(1, "sudo systemctl stop ossjp-capset-proxy.service; sudo udevadm settle")
        ssh(3, "sudo systemctl stop ossjp-capset-renderer.service")

    for vm in (1, 2):
        scp(vm, WORK / "virgl.capset", "/tmp/ossjp.capset")
        ssh(vm, "sudo install -m 0644 /tmp/ossjp.capset /etc/virgl.capset")
    for vm in VMS:
        ssh(vm, "sudo systemctl start uhmi-worker.service")
    ssh(1, "sudo systemctl start uhmi-master.service")
    for attempt in range(30):
        try:
            comm(["ListDestinations"])
            break
        except subprocess.CalledProcessError:
            if attempt == 29:
                raise
            time.sleep(1)
    comm(["LaunchApp", "trace-a", "left", "async"])
    wait_app(1, "trace-a")
    comm(["LaunchApp", "trace-b", "right", "async"])
    wait_app(2, "trace-b")


def terminal(vm):
    command = "sudo journalctl -f -n 12 -u uhmi-worker.service --output=cat"
    with subprocess.Popen(ssh_args(vm) + [command], stdout=subprocess.PIPE,
                          text=True) as process:
        for line in process.stdout:
            try:
                event = json.loads(line)
                if event.get("component") != "trace-app":
                    raise ValueError
                fields = ("frame_seq", "click_count", "device", "state", "x", "y", "key")
                details = " ".join(f"{key}={event[key]}" for key in fields if key in event)
                print(f"VM{vm} {event['app_name']} {event['event']} {details}", flush=True)
            except (ValueError, AttributeError):
                print(line, end="", flush=True)


def stop():
    # QMP sockets identify this copy's four guests without killing arbitrary PIDs.
    for vm in VMS:
        try:
            with socket.socket(socket.AF_UNIX) as connection:
                connection.settimeout(3)
                connection.connect(str(WORK / f"vm{vm}" / "qmp.sock"))
                stream = connection.makefile("rwb", buffering=0)
                stream.readline()
                for command in ("qmp_capabilities", "quit"):
                    stream.write(json.dumps({"execute": command}).encode() + b"\n")
                    while True:
                        response = json.loads(stream.readline())
                        if "return" in response or "error" in response:
                            break
        except (ConnectionRefusedError, FileNotFoundError):
            (WORK / f"vm{vm}" / "qmp.sock").unlink(missing_ok=True)
        except (OSError, ValueError):
            pass


def start():
    WORK.mkdir(exist_ok=True)
    if any((WORK / f"vm{vm}" / "qmp.sock").exists() for vm in VMS):
        raise RuntimeError("This demo is already started. Run ./demo.py stop first.")
    if not (WORK / "ubuntu.img").exists():
        print("Downloading Ubuntu 24.04 cloud image", flush=True)
        partial = WORK / "ubuntu.img.part"
        urllib.request.urlretrieve(IMAGE, partial)
        partial.replace(WORK / "ubuntu.img")
    if not (WORK / "id_ed25519").exists():
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", WORK / "id_ed25519")
    prepare_sources()
    for vm in VMS:
        prepare_disk(vm)
    try:
        for vm in VMS:
            with (WORK / f"vm{vm}" / "qemu.log").open("w") as log:
                run(*qemu_args(vm), stdout=log, stderr=log)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(install_guest, VMS))
        start_runtime()
        for vm in VMS:
            role = "sender" if vm <= 2 else "receiver"
            geometry = (
                f"100x{9 if vm <= 2 else 10}"
                f"+{68 if vm % 2 else 980}+{843 if vm <= 2 else 612}"
            )
            subprocess.Popen([
                "xterm", "-T", f"VM{vm} {role}", "-fa", "Monospace", "-fs", "11",
                "-geometry", geometry, "-e", sys.executable, str(ROOT / "demo.py"),
                "terminal", str(vm),
            ], start_new_session=True)
    except BaseException:
        stop()
        raise
    print("Ready: click the two QEMU windows and watch VM1/VM2 input logs.")
    print("Move A across both outputs: ./demo.py move trace-a bridge")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("start")
    commands.add_parser("stop")
    move = commands.add_parser("move")
    move.add_argument("app", choices=("trace-a", "trace-b"))
    move.add_argument("destination", choices=("left", "bridge", "right", "scaled"))
    for name in ("ssh", "terminal"):
        command = commands.add_parser(name)
        command.add_argument("vm", type=int, choices=VMS)
    args = parser.parse_args()
    if args.command in (None, "start"):
        start()
    elif args.command == "stop":
        stop()
    elif args.command == "move":
        comm(["MoveWindow", args.app, args.destination, "2000"])
    elif args.command == "ssh":
        args = ssh_args(args.vm)
        run(*args[:-1], "-t", args[-1], "bash -l")
    elif args.command == "terminal":
        terminal(args.vm)


if __name__ == "__main__":
    main()
