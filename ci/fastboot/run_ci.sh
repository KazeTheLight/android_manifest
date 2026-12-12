#!/usr/bin/env bash
set -euo pipefail

control_dir=$(pwd)
mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/build.log") 2>&1
phase() { printf '%s\n' "$1" > "$EVIDENCE_DIR/phase.txt"; }

read_lock() {
  python3 -c "import json,sys; print(json.load(open('ci/fastboot/expected-projects.json'))[sys.argv[1]])" "$1"
}
AOSP_MANIFEST=$(read_lock aosp_manifest_revision)
SUPERPROJECT=$(read_lock superproject_revision)
REPO_REVISION=$(read_lock repo_revision)

phase bootstrap
python3 ci/fastboot/fastboot_ci.py bootstrap
repo_launcher="$EVIDENCE_DIR/repo"

cd "$KERNEL_ROOT"
phase init
python3 "$repo_launcher" init \
  -u https://android.googlesource.com/kernel/manifest \
  -b "$AOSP_MANIFEST" --repo-rev="$REPO_REVISION" \
  --depth=1 --no-clone-bundle
mkdir -p .repo/local_manifests
cp "$control_dir/ci/fastboot/local-manifest.xml" .repo/local_manifests/klee618.xml

phase sync
python3 "$repo_launcher" sync \
  -c --no-tags --no-clone-bundle -j8 --fail-fast
python3 "$repo_launcher" manifest -r -o "$EVIDENCE_DIR/resolved-manifest.xml"

phase revision-gate
python3 "$control_dir/ci/fastboot/fastboot_ci.py" gate

phase build
bash ./kernel_device_modules-6.18/build.sh

phase stage
python3 "$control_dir/ci/fastboot/fastboot_ci.py" stage

if [ "${CHECKPOINT_MODE:-full}" = "build" ]; then
  phase checkpoint-build-complete
  exit 0
fi

phase package
python3 "$control_dir/ci/fastboot/fastboot_ci.py" package
phase completed
