#!/bin/sh
# Rebuild engine/native/*.so from source inside a pinned Debian image whose apt sources point
# at a fixed snapshot.debian.org timestamp, then require byte identity with the shipped files.
#
# Run inside debian@sha256:3cda3ca4... with the repo's engine/native mounted read-only at /src
# and ci/ mounted read-only at /ci (see .github/workflows/ci.yml, job native-rebuild).
#
# Exit codes:
#   0  both libraries byte-identical, toolchain equals ci/native_buildinfo.txt
#   1  a rebuilt library differs from the shipped one (the binary is wrong or the source changed)
#   2  the toolchain differs from ci/native_buildinfo.txt (environment drift, not a binary verdict)
#   3  the toolchain could not be installed (snapshot unreachable) -- no verdict at all
set -eu

SNAPSHOT=20261214T000000Z
cat > /etc/apt/sources.list <<EOF
deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/$SNAPSHOT trixie main
EOF
rm -f /etc/apt/sources.list.d/*

if ! apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5 update -qq >/dev/null; then
  echo "NO_VERDICT: snapshot index unreachable"; exit 3
fi
if ! DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=5 install -y -qq --no-install-recommends \
    g++=4:14.2.0-1 g++-14=14.2.0-19 libgmp-dev=2:6.3.0+dfsg-3 >/dev/null; then
  echo "NO_VERDICT: pinned toolchain could not be installed"; exit 3
fi

dpkg-query -W -f='${Package}=${Version}\n' g++ g++-14 gcc-14 cpp-14 binutils libgmp-dev libgmp10 \
  libgmpxx4ldbl libstdc++-14-dev libc6-dev | sort > /tmp/buildinfo.txt
if ! cmp -s /tmp/buildinfo.txt /ci/native_buildinfo.txt; then
  echo "TOOLCHAIN_DRIFT: installed toolchain differs from ci/native_buildinfo.txt"
  diff /ci/native_buildinfo.txt /tmp/buildinfo.txt || true
  exit 2
fi
g++ --version | head -1

mkdir /b && cp /src/*.cpp /src/*.sh /b/
sh /b/build.sh && sh /b/build_tensor.sh
rc=0
for f in libcg_gmp.so libcg_tensor.so; do
  if cmp -s "/b/$f" "/src/$f"; then
    echo "IDENTICAL $f"
  else
    echo "DIFFERS $f"; sha256sum "/b/$f" "/src/$f"; rc=1
  fi
done
exit $rc
