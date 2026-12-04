#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
stage="${1:-all}"
profile="${2:-draft}"
blender="${BLENDER:-/snap/bin/blender}"
python="${PYTHON:-$PWD/.venv/bin/python}"
export __NV_PRIME_RENDER_OFFLOAD=1
export __GLX_VENDOR_LIBRARY_NAME=nvidia
mkdir -p build output
scene="output/family_connect_v001.blend"
if [[ "$profile" != "draft" ]]; then
    scene="output/family_connect_v001_${profile}.blend"
fi
case "$stage" in
    setup)
        python3 -m venv .venv
        .venv/bin/pip install -r requirements.txt
        ;;
    probe)
        "$blender" -b -t 4 --python scripts/probe.py
        ;;
    build)
        "$blender" -b -t 4 --python scripts/build_scene.py -- --profile "$profile" --output "$scene"
        ;;
    keys)
        "$blender" -b "$scene" -t 4 --python scripts/render.py -- --mode keys
        "$python" scripts/assemble.py keys --profile "$profile"
        ;;
    render)
        "$blender" -b "$scene" -t 4 --python scripts/render.py -- --mode animation
        ;;
    resume)
        "$blender" -b "$scene" -t 4 --python scripts/render.py -- --mode animation --resume
        ;;
    assemble|validate)
        "$python" scripts/assemble.py "$stage" --profile "$profile"
        ;;
    package)
        "$python" scripts/package.py --profile "$profile"
        ;;
    all)
        "$PWD/scripts/run.sh" build "$profile"
        "$PWD/scripts/run.sh" keys "$profile"
        "$PWD/scripts/run.sh" render "$profile"
        "$PWD/scripts/run.sh" assemble "$profile"
        "$PWD/scripts/run.sh" validate "$profile"
        "$PWD/scripts/run.sh" package "$profile"
        ;;
    *)
        printf 'Usage: %s setup|probe|build|keys|render|resume|assemble|validate|package|all [draft|final]\n' "$0" >&2
        exit 2
        ;;
esac
