#!/bin/sh
# Build dist/tcpviewx_<version>_all.deb
set -eu
cd "$(dirname "$0")"
VERSION=1.1
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
lib=$root/usr/lib/tcpviewx

install -Dm755 -t "$lib" tcpviewx/gui.py tcpviewx/con.py tcpviewx/helper.py
install -m644 -t "$lib" tcpviewx/core.py
install -d "$root/usr/bin" "$root/DEBIAN"
ln -s ../lib/tcpviewx/gui.py "$root/usr/bin/tcpviewx"
ln -s ../lib/tcpviewx/con.py "$root/usr/bin/tcpvconx"
install -Dm644 -t "$root/usr/share/applications" data/tcpviewx.desktop
install -Dm644 -t "$root/usr/share/icons/hicolor/scalable/apps" data/tcpviewx.svg

doc=$root/usr/share/doc/tcpviewx
install -d "$doc"
printf '%s\n' "tcpviewx, Copyright (C) 2026 Stavros" \
    "License: GPL-3.0-only. Full text: /usr/share/common-licenses/GPL-3" \
    "Source: https://github.com/d3codedvision/tcpviewx" > "$doc/copyright"
chmod 644 "$doc/copyright"

cat > "$root/DEBIAN/control" <<EOF
Package: tcpviewx
Version: $VERSION
Section: net
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, python3-psutil, iproute2, pkexec | policykit-1
Maintainer: Stavros <d3codedvision@users.noreply.github.com>
Homepage: https://github.com/d3codedvision/tcpviewx
Description: TCP/UDP endpoint viewer, in the style of Sysinternals TCPView
 Live table of sockets and their processes, with change highlighting,
 CSV export, connection closing and a command line tool (tcpvconx).
EOF

mkdir -p dist
dpkg-deb --root-owner-group --build "$root" "dist/tcpviewx_${VERSION}_all.deb"
