#!/usr/bin/env bash
# Usage: tests/run.sh <path to a MeshCore clone> [old|patches|all]
# Compiles MeshCore's own packet code natively, with a fake radio. Needs git and g++. Changes nothing in the clone.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
clone="$(cd "${1:?give the path to a MeshCore clone}" && pwd)"
what="${2:-all}"
base="$(cat "$here/../patches/BASE")"
releases="repeater-v1.9.1 repeater-v1.11.0 repeater-v1.13.0 repeater-v1.14.1 repeater-v1.17.0 repeater-v1.19.0"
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
    flags=()
    grep -q "calcSharedSecret(uint8_t\* secret, const uint8_t\*" "$build/$tag/src/Identity.h" || flags+=("-DSECRET_ARG=const Identity&")
    grep -q "getOutboundTotal" "$build/$tag/src/Dispatcher.h" || flags+=("-DQUEUE_LENGTH=getOutboundCount(0xFFFFFFFF)")
    echo "== $tag"
    compile "$tag" old_firmware_test.cpp "${flags[@]}"
    "$build/run" || status=1
  done
fi

if [[ $what == patches || $what == all ]]; then
  export_tree "$base" patched
  for p in "$here"/../patches/*.patch; do (cd "$build/patched" && patch -s -p1 < "$p"); done
  echo "== all patches on $base"
  flags=(-DPATCHED -DADAPTIVE_RELAY -DNEIGHBOUR_MAPS -DCHANNEL_SENSING -DRELAY_NEWER_VERSIONS -DTELL_HOME_REPEATER)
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
