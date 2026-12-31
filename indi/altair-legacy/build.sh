#!/bin/sh
# Builds the shim and a driver wrapper for the GPCAM (MT9M034M, 16d0:0b2a)
# under INDI: indiserver runs build/bin/indi_altair_legacy_ccd, which is
# the system's unmodified indi_altair_ccd with the legacy library in place
# of libaltaircam.so and the shim preloaded, for that driver alone. The
# system libaltaircam.so (the 183M's) is never touched.
#   indi/altair-legacy/build.sh          build, check, and run the shim's own test
# Nothing here opens a camera.
set -eu
export LC_ALL=C
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
legacy="$root/vendor/altair-legacy/libaltaircamlegacy.so.1.24.11330"
b="$here/build"
mkdir -p "$b/lib" "$b/bin" "$b/test"
cc -O2 -Wall -Wextra -fPIC -shared -o "$b/lib/libaltairshim.so" "$here/shim.c"

# The shim's own test, against a pretend legacy library (its own folder).
cc -Wall -fPIC -shared -o "$b/test/libaltaircam.so" "$here/test/pretend_legacy.c"
cc -Wall -o "$b/test/shimtest" "$here/test/driver.c" -L"$b/test" -L"$b/lib" \
   -laltairshim -laltaircam -Wl,-rpath,"$b/test:$b/lib"
"$b/test/shimtest"

[ -f "$legacy" ] || { echo "no legacy library at $legacy" >&2; exit 1; }
ln -sf "$legacy" "$b/lib/libaltaircam.so"
ln -sf "$legacy" "$b/lib/libaltaircam.so.1"

# Every Altaircam_ call the driver imports must be in the legacy library or the shim.
# INDI 1.9.9's driver, the one shim.c is written for and proven with. Where the system's INDI is newer (27 December 2026),
# the copy kept from it, with its library.
kept="$HOME/kstars-dev/indi-1.9.9"
if [ -x "$kept/bin/indi_altair_ccd" ]; then drv="$kept/bin/indi_altair_ccd"; libs="$b/lib:$kept/lib"
elif drv=$(command -v indi_altair_ccd); then libs="$b/lib"
else
    echo "INDI 1.9.9's Altair driver (indi_altair_ccd) is not here. Newer INDI calls its own indi_altaircam_ccd, and this has not been made to" >&2
    echo "work with that one: the guide camera takes frames (./ty guidecam snap), but PHD2 cannot use it on this computer yet." >&2
    exit 1
fi
need=$(nm -D --undefined-only "$drv" | awk '/Altaircam_/{print $2}' | sort -u)
have=$( (nm -D --defined-only "$legacy"; nm -D --defined-only "$b/lib/libaltairshim.so") | awk '/Altaircam_/{print $3}' | sort -u)
printf '%s\n' "$have" > "$b/have.txt"
missing=$(printf '%s\n' "$need" | comm -23 - "$b/have.txt")
if [ -n "$missing" ]; then echo "still missing: $missing" >&2; exit 1; fi
echo "driver: all $(printf '%s\n' "$need" | wc -l) Altaircam_ calls it imports are provided"

cat > "$b/bin/indi_altair_legacy_ccd" <<W
#!/bin/sh
# The GPCAM through INDI's own Altair driver (made by indi/altair-legacy/build.sh).
LD_LIBRARY_PATH="$libs\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}" LD_PRELOAD="$b/lib/libaltairshim.so" exec "$drv" "\$@"
W
chmod +x "$b/bin/indi_altair_legacy_ccd"
echo "wrapper: $b/bin/indi_altair_legacy_ccd"
