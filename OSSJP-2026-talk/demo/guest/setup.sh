#!/usr/bin/env bash
# Install the demo inside one Ubuntu 24.04 guest, after unpacking the bundle.
set -euo pipefail

if [[ $# != 1 || ! $1 =~ ^[1-4]$ ]]; then
    echo 'Usage: sudo bash guest/setup.sh VM_ID' >&2
    exit 2
fi

vm_id=$1
prefix=/opt/uhmi-lab
source_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
sources=$source_root/sources
build=$prefix/build
kernel=$(uname -r)

# Keep background package maintenance from restarting the running demo.
systemctl mask --now apt-daily.timer apt-daily-upgrade.timer
echo 'Waiting for existing package maintenance to finish (up to 10 minutes).'
timeout 600 bash -c '
    while systemctl show -p ActiveState --value apt-daily.service apt-daily-upgrade.service |
            grep -Eq "^(active|activating|deactivating|reloading)$"; do
        sleep 2
    done
'

if [[ -f $prefix/.ready ]]; then
    echo "VM$vm_id: using the installed demo."
    exit 0
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
    build-essential cmake pkg-config git ca-certificates bc golang-go \
    libegl1-mesa-dev libgles2-mesa-dev libwayland-dev wayland-protocols libgbm-dev \
    libvirglrenderer-dev libinput-dev libudev-dev libsystemd-dev libxkbcommon-dev \
    libjansson-dev libdrm-dev libegl-mesa0 libgl1-mesa-dri libgles2 libgbm1 \
    weston kbd kmod udev acl python3

# Build against the running sender kernel; do not upgrade it or reboot midway.
if (( vm_id <= 2 )); then
    apt-get install -y --no-install-recommends "linux-headers-$kernel"
fi

install -d -m 0755 "$prefix/bin" "$prefix/lib" "$prefix/config"
install -d -o ubuntu -g ubuntu -m 0755 "$build"
chown -R ubuntu:ubuntu "$sources" "$source_root/app" "$build"
usermod -a -G video,render,input ubuntu

build_jobs=2

build_cmake() {
    local name=$1 component_source=$2
    shift 2
    runuser -u ubuntu -- cmake -S "$component_source" -B "$build/$name" \
        -DCMAKE_BUILD_TYPE=RelWithDebInfo \
        -DCMAKE_INSTALL_PREFIX="$prefix" \
        -DCMAKE_INSTALL_LIBDIR=lib \
        -DCMAKE_INSTALL_RPATH="$prefix/lib" "$@"
    runuser -u ubuntu -- cmake --build "$build/$name" --parallel "$build_jobs"
    cmake --install "$build/$name"
}

# The proxy's public interface needs this header, even on receiver builds.
install -D -m 0644 "$sources/virtio-loopback-driver/virtio_lo.h" \
    /usr/include/linux/virtio_lo.h
build_cmake remote-virtio-gpu "$sources/remote-virtio-gpu" \
    -DCMAKE_INSTALL_SYSCONFDIR=etc
install -m 0644 "$sources/remote-virtio-gpu/settings/virgl.capset" \
    "$prefix/config/virgl.capset.reference"
build_cmake rvgpu-wlproxy "$sources/rvgpu-wlproxy" -DTARGET_ENV=drm
build_cmake trace-app "$source_root/app"

# Noble's Go 1.22 selects the pinned grpc branch in the upstream Makefile.
runuser -u ubuntu -- env GOTOOLCHAIN=local GOMAXPROCS=2 \
    make -C "$sources/unified-hmi" mod
for command in uhmi-worker-node uhmi-master-node uhmi-comm; do
    (
        cd "$sources/unified-hmi"
        runuser -u ubuntu -- env GOTOOLCHAIN=local GOMAXPROCS=2 CGO_ENABLED=1 \
            go build -p 2 -buildvcs=false -o "$build/$command" "./cmd/$command"
    )
    install -m 0755 "$build/$command" "$prefix/bin/$command"
done

printf '%s\n' "$prefix/lib" > /etc/ld.so.conf.d/uhmi-lab.conf
ldconfig
install -m 0644 "$sources/remote-virtio-gpu"/settings/udev/*.rules \
    /etc/udev/rules.d/
udevadm control --reload-rules

if (( vm_id <= 2 )); then
    runuser -u ubuntu -- make -C "/lib/modules/$kernel/build" \
        M="$sources/virtio-loopback-driver" -j "$build_jobs" modules
    install -D -m 0644 "$sources/virtio-loopback-driver/virtio-lo.ko" \
        "/lib/modules/$kernel/extra/virtio-lo.ko"
    depmod -a "$kernel"
    modprobe virtio_gpu
    modprobe uinput
    modprobe virtio_lo
    printf 'virtio_gpu\nuinput\nvirtio_lo\n' > /etc/modules-load.d/uhmi-lab.conf
fi
udevadm trigger --subsystem-match=drm
udevadm trigger --subsystem-match=misc
udevadm settle --timeout=30

install -m 0644 "$source_root/config/virtual-screen-def.json" \
    "$source_root/config/app-list-def.json" "$prefix/config/"
install -m 0755 "$source_root/guest/run-app" "$prefix/bin/run-app"
install -m 0644 "$source_root/guest/weston.ini" "$prefix/config/weston.ini"
install -m 0644 "$source_root/guest/services/uhmi-worker.service" \
    /etc/systemd/system/uhmi-worker.service
if (( vm_id == 1 )); then
    install -m 0644 "$source_root/guest/services/uhmi-master.service" \
        /etc/systemd/system/uhmi-master.service
fi
if (( vm_id >= 3 )); then
    install -m 0644 "$source_root/guest/services/uhmi-weston.service" \
        /etc/systemd/system/uhmi-weston.service
    install -D -m 0644 "$source_root/guest/services/uhmi-worker-receiver.conf" \
        /etc/systemd/system/uhmi-worker.service.d/receiver.conf
fi
systemctl daemon-reload

# These processes outlive SSH, and receiver Weston needs a logind seat session.
loginctl enable-linger ubuntu
systemctl start user@1000.service

# The host starts Weston, measures capsets, and then starts workers and master.
touch "$prefix/.ready"
echo "VM$vm_id: demo installed."
