# INDI's client library as a package, for PHD2 on the reviewer's server (Ubuntu 24.04): PHD2's own PPA asks for libindi1, which INDI's PPA
# no longer builds for that Ubuntu (31 December 2026). Built and tried in a container; needs Docker. The package is left in the folder below.
set -eu
W=~/telescopeyoke-laptop/libindi1; mkdir -p $W; cd $W
cat > in.sh <<'IN'
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq; apt-get install -y -qq git ca-certificates cmake g++ libnova-dev zlib1g-dev libcurl4-gnutls-dev libgsl-dev libjpeg-dev libcfitsio-dev libfftw3-dev libtheora-dev libusb-1.0-0-dev libev-dev pkg-config gnupg software-properties-common xvfb >/dev/null 2>&1
git clone -q --depth 1 -b v2.2.4 https://github.com/indilib/indi /src
cmake -S /src -B /b -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib/x86_64-linux-gnu -DINDI_BUILD_DRIVERS=OFF -DINDI_BUILD_SERVER=OFF -DINDI_BUILD_CLIENT=ON -DINDI_BUILD_EXAMPLES=OFF -DINDI_BUILD_UNITTESTS=OFF > /o/cmake.txt 2>&1
make -C /b -j6 indiclient > /o/make.txt 2>&1
rm -rf /p; mkdir -p /p/DEBIAN /p/usr/lib/x86_64-linux-gnu
find /b -name 'libindiclient.so.2*' -exec cp -a {} /p/usr/lib/x86_64-linux-gnu/ \;
strip /p/usr/lib/x86_64-linux-gnu/*.so.2.*
cat > /p/DEBIAN/control <<C
Package: libindi1
Version: 2.2.4-ty1
Architecture: amd64
Maintainer: TelescopeYoke <noreply@example.invalid>
Depends: libc6, libstdc++6, libnova-0.16-0t64, zlib1g
Description: INDI's client library, v2.2.4 from its own source, for PHD2 on Ubuntu 24.04
C
dpkg-deb --root-owner-group -b /p /o/libindi1.deb
add-apt-repository -y ppa:pch/phd2 >/dev/null 2>&1
apt-get install -y -qq --no-install-recommends /o/libindi1.deb phd2 >/dev/null 2>&1 && echo installed
B=$(ls /usr/bin/phd2.bin /usr/lib/phd2/phd2.bin 2>/dev/null | head -1); echo "$B"; ldd "$B" | grep -i "indi\|not found" || true
Xvfb :7 >/dev/null 2>&1 & sleep 2; (DISPLAY=:7 timeout 15 phd2 > /o/phd2.txt 2>&1 || echo "phd2 ended $?"); tail -3 /o/phd2.txt
chown 1000:1000 /o/*
IN
docker run --rm -v $W:/o ubuntu:24.04 bash /o/in.sh
ls -la $W/libindi1.deb; sha256sum $W/libindi1.deb
