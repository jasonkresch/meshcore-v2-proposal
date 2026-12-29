#!/usr/bin/env bash
# Usage: tests/run.sh <path to a MeshCore clone> [old|patches|all]
# Compiles MeshCore's own packet code natively, with a fake radio. Needs git and g++. Changes nothing in the clone.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
clone="$(cd "${1:?give the path to a MeshCore clone}" && pwd)"
what="${2:-all}"
base="$(cat "$here/../patches/BASE")"
releases="$(git -C "$clone" tag | grep '^repeater-v' | sort -V)"      # all of them, since March 2025
build="$(mktemp -d)"
trap 'rm -rf "${build:?}"' EXIT
status=0

export_tree() { mkdir -p "$build/$2"; git -C "$clone" archive "$1" src examples docs | tar x -C "$build/$2"; }

# Arduino stand-ins from MeshCore's own tests; real AES and SHA-256 from ../reference
mkdir "$build/mocks"
for f in Arduino.h Stream.h; do git -C "$clone" show "$base:test/mocks/$f" > "$build/mocks/$f"; done

compile() {   # tree, test file, extra flags...
  local src="$build/$1/src" test="$2"; shift 2
  g++ -std=c++17 -w -fpermissive -include stdio.h -include stdint.h -include string.h -include math.h "$@" \
    -I"$build/mocks" -I"$here/../reference/cpp/host" -I"$src" -I"$here" "$here/$test" "$src"/{Mesh,Dispatcher,Packet,Utils}.cpp \
    "$src"/helpers/{StaticPoolPacketManager,AdvertDataHelpers}.cpp ${extra:-} -o "$build/run"
}

if [[ $what == old || $what == all ]]; then
  for tag in $releases; do
    export_tree "$tag" "$tag"
    src="$build/$tag/src"
    has() { grep -q "$1" "$src/$2"; }
    flags=(-g -fsanitize=address,undefined -fno-sanitize=alignment)
    has "calcSharedSecret(uint8_t\* secret, const uint8_t\*" Identity.h || flags+=("-DSECRET_ARG=const Identity&")
    has "calcSharedSecret(.*) const" Identity.h || flags+=("-DSECRET_CONST=")
    has "void startSendRaw" Dispatcher.h && flags+=("-DSEND_RESULT=void")
    has "getOutboundCount(uint32_t" Dispatcher.h && flags+=("-DQUEUE_LENGTH=getOutboundCount(Parts::millis.now + 100000)")
    has "getOutboundCount() const" Dispatcher.h && ! has "getOutboundTotal" Dispatcher.h && flags+=("-DQUEUE_LENGTH=getOutboundCount()")
    has "getFeat1" helpers/AdvertDataHelpers.h || flags+=(-DNO_FEATURES)
    has "isValidPathLen" Packet.h && flags+=(-DLONG_IDS=1)
    has "hasTransportCodes" Packet.h && flags+=(-DREGIONS=1)
    has "routeDirectRecvAcks" Mesh.h && ! has "createAck(packet->payload" Mesh.cpp && flags+=(-DSHORT_ACKS=1)
    # before 1.6.2, a repeater takes its ID off a route with a memcpy that overlaps. This works on the devices, but the checks object
    sed -i 's/^\( *\)memcpy(pkt->path, &pkt->path/\1memmove(pkt->path, \&pkt->path/' "$src/Mesh.cpp"
    echo "== $tag"
    compile "$tag" old_firmware_test.cpp "${flags[@]}"
    ASAN_OPTIONS=detect_leaks=0 "$build/run" > "$build/log" 2>&1 && tail -1 "$build/log" || { cat "$build/log"; status=1; }
    compile "$tag" every_packet_test.cpp "${flags[@]}"
    ASAN_OPTIONS=detect_leaks=0 "$build/run" "$here/every_packet.txt" || status=1
    rm -r "${build:?}/$tag"
  done
fi

if [[ $what == patches || $what == all ]]; then
  export_tree "$base" patched
  for p in "$here"/../patches/*.patch; do (cd "$build/patched" && patch -s -p1 < "$p"); done
  echo "== all patches on $base"
  flags=(-DPATCHED -DADAPTIVE_RELAY -DNEIGHBOUR_MAPS -DCHANNEL_SENSING -DPRIVATE_FIRST -DRELAY_NEWER_VERSIONS -DTELL_HOME_REPEATER -DFLOOD_RESEND -DAUTO_FLOOD_LIMIT)
  extra="$build/patched/src/helpers/NeighbourMaps.cpp $build/patched/src/helpers/Dependents.cpp"
  compile patched patches_test.cpp "${flags[@]}" -DADV_CAPABILITIES=0x0031
  "$build/run" || status=1
  compile patched patches_test.cpp "${flags[@]}" > /dev/null
  "$build/run" > "$build/log" || { cat "$build/log"; status=1; }
  echo "== all patches, but without their build options: the same as before"
  extra=""
  compile patched old_firmware_test.cpp
  "$build/run" > "$build/log" && tail -1 "$build/log" || { cat "$build/log"; status=1; }
fi
exit $status
