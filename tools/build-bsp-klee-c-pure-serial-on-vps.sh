#!/usr/bin/env bash
# Full bsp-klee-c (pure) fastboot-images build ON a VPS.
#
# USER DECISION (2026-12-13): build the pure bsp-klee-c kernel on this VPS
# as an alternative to the GitHub Actions workflow (klee-fastboot.yml on
# branch ci/bsp-klee-c-pure). "Pure" means the base ci/fastboot-images
# pins with NO stacked pin bumps (no serial-console defconfig, no mtdoops
# partition logging, no SELinux firmware_load patch).
#
# Boundaries that still apply (mirrors CI exactly):
#   - sources stay at the pinned revisions in ci/fastboot/expected-
#     projects.json + local-manifest.xml; the only code change for VPS
#     resume is FASTBOOT_RESUME=1 allowing bootstrap to reuse a synced
#     workspace instead of refusing it
#   - this script performs no device operations and never flashes;
#     flashing the produced images is a separate manual step by the user
#   - packaging follows ci/fastboot/run_ci.sh + fastboot_ci.py package
#     exactly as in CI (boot/vendor_boot/init_boot/vendor_dlkm images)
#
# SERIAL AUDIT (binding constraint for this branch, verified 2026-12-13):
# The pinned kernel (7115086f) enables BOTH the configfs serial function
# (CONFIG_USB_CONFIGFS_SERIAL=y, already used by Android gadget userspace:
# fastbootd/recovery/adbd bind functions through configfs) and the legacy
# composite gadget (CONFIG_USB_G_SERIAL=y) plus its console registration
# (CONFIG_U_SERIAL_CONSOLE=y, u_serial.c gs_console_init). Both paths call
# gserial_alloc_line()/gserial_connect() on the SAME port pool, and the
# legacy gadget claims the whole controller at bind time. Enabling the
# legacy console path therefore risks displacing the configfs functions
# that fastbootd and recovery depend on.
# Requirement for any build from this branch: the kernel console must be
# attached ONLY to the configfs serial function (line 0), the legacy
# gadget must stay disabled, and no cmdline/console change may redirect
# userspace consoles (ttyGS0 for adbd/recovery is userspace-owned).
# This script does not patch those configs by itself; treat any build
# whose config enables CONFIG_USB_G_SERIAL=y as NOT meeting the
# requirement until the configfs-only console path is proven on device.
#
# Usage:
#   bash tools/build-bsp-klee-c-pure-on-vps.sh
#   INSTALL_DEPS=0 bash tools/build-bsp-klee-c-pure-on-vps.sh   # no sudo hosts
#   WORKDIR=/opt/android-manifest-ci RUNNER_TEMP=/opt/klee-tmp \
#     bash tools/build-bsp-klee-c-pure-on-vps.sh
#   CLEAN_WORKSPACE=1 bash tools/build-bsp-klee-c-pure-on-vps.sh  # delete old ws
#   UPLOAD_IMAGES=1 bash tools/build-bsp-klee-c-pure-on-vps.sh   # publish .img files
#
# Auto-resume: re-running without CLEAN_WORKSPACE=1 continues an existing
# synced workspace without re-syncing and without rebuilding completed
# objects (repo sync and the legacy build are both incremental). Previous
# out-fastboot images are moved aside before a resume re-package. A dirty
# checkout does not block resume either: pre-existing tracked modifications
# are stashed (named, recoverable) before the fast-forward update.

set -euo pipefail

REPO_SLUG="KazeTheLight/android_manifest"
REPO_URL="https://github.com/${REPO_SLUG}.git"
WORKDIR="${WORKDIR:-${HOME}/android-manifest-ci}"
RUNNER_TEMP="${RUNNER_TEMP:-${HOME}/klee-runner-tmp}"
case "${KERNEL_ROOT:-}" in
  "${RUNNER_TEMP}/bsp-klee-c-pure"|"${RUNNER_TEMP}/bsp-klee-c-pure-serial/"*) ;;
  "")
    KERNEL_ROOT="${RUNNER_TEMP}/bsp-klee-c-pure" ;;
  *)
    echo "WARN: ignoring preset KERNEL_ROOT=${KERNEL_ROOT} (not a bsp-klee-c-pure workspace; likely leftover session from another track)" >&2
    KERNEL_ROOT="${RUNNER_TEMP}/bsp-klee-c-pure" ;;
esac
BRANCH="${BRANCH:-ci/fastboot-serial-kernel-only}"
MIN_FREE_GB="${MIN_FREE_GB:-110}"
MIN_MEM_GB="${MIN_MEM_GB:-16}"
DOCROOT="${DOCROOT:-/var/www/html/kazethelight}"
BASE_URL="${BASE_URL:-https://ferrari.serverhive.in/kazethelight}"

fail() { echo "ERROR: $*" >&2; exit 2; }

[ "$(uname -s)" = "Linux" ] || fail "this script builds on Linux only"
[ "$(uname -m)" = "x86_64" ] || fail "pinned prebuilts require Linux x86_64 (got: $(uname -m))"
case "${KERNEL_ROOT}" in
  "${RUNNER_TEMP}"/*) ;;
  *) fail "KERNEL_ROOT must be under RUNNER_TEMP" ;;
esac
[ "${KERNEL_ROOT}" != "${RUNNER_TEMP}" ] || fail "KERNEL_ROOT must not equal RUNNER_TEMP"

# --- Resource preflight -------------------------------------------------------
mkdir -p "${RUNNER_TEMP}"
free_gb="$(df -BG "${RUNNER_TEMP}" | awk 'NR==2 {gsub(/G/,"",$4); print $4}')"
mem_gb=0
if [ -r /proc/meminfo ]; then
  mem_kb="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
  mem_gb=$(( mem_kb / 1024 / 1024 ))
fi
echo "==> Host: $(uname -m), RAM ${mem_gb}GB, free disk at ${RUNNER_TEMP}: ${free_gb}GB, nproc=$(nproc 2>/dev/null || echo '?')"
[ "${free_gb}" -ge "${MIN_FREE_GB}" ] || \
  fail "need >=${MIN_FREE_GB}GB free disk for sync+build outputs (have ${free_gb}GB)"
[ "${mem_gb}" -ge "${MIN_MEM_GB}" ] || \
  echo "WARN: RAM ${mem_gb}GB < ${MIN_MEM_GB}GB recommended; build may OOM or be very slow" >&2

# --- Host prerequisites -------------------------------------------------------
missing=""
for tool in git python3 rsync; do
  command -v "${tool}" >/dev/null 2>&1 || missing="${missing} ${tool}"
done
if [ -n "${missing}" ] || [ "${INSTALL_DEPS:-1}" = "1" ]; then
  if command -v apt-get >/dev/null 2>&1; then
    echo "==> Installing host prerequisites via apt-get (missing:${missing:- none})"
    sudo_env=""
    [ "$(id -u)" -ne 0 ] && sudo_env="sudo"
    DEBIAN_FRONTEND=noninteractive ${sudo_env} apt-get update
    DEBIAN_FRONTEND=noninteractive ${sudo_env} apt-get install -y --no-install-recommends \
      ca-certificates device-tree-compiler git gnupg binutils-aarch64-linux-gnu \
      erofs-utils kmod lz4 openssl python3 rsync zip \
      build-essential bc flex bison libssl-dev libelf-dev cpio xz-utils zstd curl wget unzip
  else
    [ -z "${missing}" ] || fail "missing tools:${missing} and apt-get is unavailable"
    echo "==> apt-get unavailable; assuming CI-like host tools are present"
  fi
fi

# --- Clone or fast-forward-update the checkout ------------------------------
# Resume must not die on a dirty checkout: previous sessions leave tracked
# modifications behind (template experiments, line-ending churn, generated
# files). Stash them so the fast-forward below can proceed; the stash is
# kept and named so nothing is silently lost.
if [ -d "${WORKDIR}/.git" ]; then
  echo "==> Updating existing checkout in ${WORKDIR}"
  cd "${WORKDIR}"
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    stash_name="bsp-klee-c-pure-resume-$(date +%Y%m%d%H%M%S)"
    git stash push -m "${stash_name}" >/dev/null 2>&1 || \
      fail "checkout has tracked modifications and git stash failed; resolve manually then re-run"
    echo "==> Stashed pre-existing checkout changes as '${stash_name}' (recover with: git stash list)"
  fi
  git fetch origin "${BRANCH}"
  git checkout "${BRANCH}"
  git merge --ff-only "origin/${BRANCH}"
else
  echo "==> Cloning ${REPO_URL} into ${WORKDIR}"
  git clone --branch "${BRANCH}" "${REPO_URL}" "${WORKDIR}"
  cd "${WORKDIR}"
fi
echo "==> HEAD: $(git rev-parse --short HEAD) ($(git log -1 --format=%s))"

# --- Workspace state: fresh, resume, or clean --------------------------------
RESUME=0
if [ -e "${KERNEL_ROOT}" ]; then
  if [ "${CLEAN_WORKSPACE:-0}" = "1" ]; then
    echo "==> CLEAN_WORKSPACE=1: removing old workspace ${KERNEL_ROOT}"
    rm -rf "${KERNEL_ROOT}"
  elif [ -d "${KERNEL_ROOT}/.repo/manifests" ]; then
    RESUME=1
    echo "==> Existing synced workspace found, auto-resuming: ${KERNEL_ROOT}"
  else
    fail "workspace ${KERNEL_ROOT} exists but has no .repo/manifests (partial init?). Re-run with CLEAN_WORKSPACE=1 to delete it."
  fi
fi

# --- Helper tests (before the long sync/build) --------------------------------
echo "==> Running fastboot helper tests"
python3 -B -m unittest discover -s ci/fastboot -p 'test_*.py'

# --- Environment (CI-like, as run_ci.sh/fastboot_ci.py expect) ----------------
export GITHUB_ACTIONS=true
export GITHUB_REPOSITORY="${REPO_SLUG}"
export RUNNER_TEMP
export KERNEL_ROOT
export EVIDENCE_DIR="${WORKDIR}/ci-evidence"
export GITHUB_SHA="$(git rev-parse HEAD)"
export GITHUB_RUN_ID="vps-manual"
export GITHUB_RUN_ATTEMPT="1"
if [ "${RESUME}" -eq 1 ]; then
  export FASTBOOT_RESUME=1
  export GITHUB_SHA="$(git -C "${KERNEL_ROOT}/.repo/manifests" rev-parse HEAD)"
  echo "==> Resume mode: GITHUB_SHA from synced manifests (${GITHUB_SHA})"
  if [ -e "${KERNEL_ROOT}/out-fastboot" ]; then
    mv "${KERNEL_ROOT}/out-fastboot" "${KERNEL_ROOT}/out-fastboot.bak-$(date +%H%M%S)"
    echo "==> Moved previous out-fastboot aside for re-package"
  fi
fi

echo "==> Workspace: ${KERNEL_ROOT}"
echo "==> Branch: ${BRANCH} (pure pins: no serial-console/mtdoops/fwload bumps)"
echo "==> Steps: run_ci.sh (bootstrap/init/sync/gate/build/stage/package) -> diagnostics"

# Live log publishing: run_ci.sh already streams everything into
# $EVIDENCE_DIR/build.log; republish it to the docroot every few seconds.
LIVE_PID=""
publish_live_once() {
  local tmp="${DOCROOT}/.bsp-klee-c-pure-serial-build.log.txt.tmp"
  {
    echo "=== bsp-klee-c-pure live build log $(date -Is) ==="
    [ -f "${EVIDENCE_DIR}/phase.txt" ] && echo "phase: $(cat "${EVIDENCE_DIR}/phase.txt")"
    [ -f "${EVIDENCE_DIR}/build.log" ] && tr '\r' '\n' < "${EVIDENCE_DIR}/build.log"
  } > "${tmp}" 2>/dev/null || return 0
  mv "${tmp}" "${DOCROOT}/bsp-klee-c-pure-serial-build.log.txt" 2>/dev/null || true
}
start_live_publish() {
  mkdir -p "${DOCROOT}" 2>/dev/null || return 0
  (
    while true; do
      publish_live_once
      sleep 5
    done
  ) &
  LIVE_PID=$!
  echo "==> LIVE LOG: ${BASE_URL}/bsp-klee-c-pure-serial-build.log.txt"
}
stop_live_publish() {
  if [ -n "${LIVE_PID}" ]; then
    kill "${LIVE_PID}" 2>/dev/null || true
    LIVE_PID=""
  fi
  publish_live_once
}
trap stop_live_publish EXIT
start_live_publish

step_rc=0
set +e
bash ci/fastboot/run_ci.sh
step_rc=$?
set -e
if [ "${step_rc}" -ne 0 ]; then
  echo "WARN: run_ci.sh failed (rc=${step_rc})" >&2
fi

set +e
python3 ci/fastboot/fastboot_ci.py diagnostics
diag_rc=$?
set -e

# --- Always publish evidence after a run ---------------------------------------
upload_logs() {
  local stamp out
  stamp="$(date +%Y%m%d-%H%M%S)"
  out="${HOME}/bsp-klee-c-pure-serial-log-${stamp}.tar.gz"
  [ -d "${WORKDIR}/ci-evidence" ] || return 0
  tar -czf "${out}" -C "${WORKDIR}" ci-evidence 2>/dev/null || return 0
  if mkdir -p "${DOCROOT}" 2>/dev/null && cp "${out}" "${DOCROOT}/" 2>/dev/null; then
    echo "==> LOG MIRROR: ${BASE_URL}/$(basename "${out}")"
    sha256sum "${out}" || true
  fi
}
stop_live_publish
upload_logs || echo "WARN: automatic log upload skipped (docroot not writable?)" >&2

echo "==> Evidence: ${WORKDIR}/ci-evidence/ (build.log, phase.txt, milestones in summary)"
if [ -f "${WORKDIR}/ci-evidence/summary.md" ]; then
  cat "${WORKDIR}/ci-evidence/summary.md"
fi

if [ "${step_rc}" -eq 0 ] && [ -f "${KERNEL_ROOT}/out-fastboot/boot.img" ]; then
  echo "==> Fastboot images ready in ${KERNEL_ROOT}/out-fastboot/"
  ls -lh "${KERNEL_ROOT}/out-fastboot/"
  sha256sum "${KERNEL_ROOT}/out-fastboot/boot.img" || true
  if [ "${UPLOAD_IMAGES:-0}" = "1" ] && mkdir -p "${DOCROOT}/bsp-klee-c-pure" 2>/dev/null; then
    cp "${KERNEL_ROOT}/out-fastboot/"*.img "${DOCROOT}/bsp-klee-c-pure-serial/" 2>/dev/null || true
    for img in "${KERNEL_ROOT}/out-fastboot/"*.img; do
      echo "==> IMAGE MIRROR: ${BASE_URL}/bsp-klee-c-pure-serial/$(basename "${img}")"
    done
    # One full package for single-download: all images from this same build
    # plus their checksums, zipped at the docroot.
    cp "${WORKDIR}/tools/flash-bsp-klee-c-pure.sh" "${WORKDIR}/tools/flash-bsp-klee-c-pure.bat" \
       "${KERNEL_ROOT}/out-fastboot/" 2>/dev/null || true
    (cd "${KERNEL_ROOT}/out-fastboot" \
      && sha256sum boot.img vendor_boot.img init_boot.img vendor_dlkm.img > SHA256SUMS.txt \
      && zip -q -9 "${DOCROOT}/bsp-klee-c-pure-serial-full.zip" \
           boot.img vendor_boot.img init_boot.img vendor_dlkm.img SHA256SUMS.txt \
           flash-bsp-klee-c-pure.sh flash-bsp-klee-c-pure.bat) \
      && echo "==> FULL PACKAGE: ${BASE_URL}/bsp-klee-c-pure-serial-full.zip"
  fi
  echo "    NOTE: flash boot+vendor_boot(+init_boot/vendor_dlkm) only as a set"
  echo "    from this same build. This script performs no device operations."
  exit 0
fi

echo "==> Resume automatically: fix the cause, pull, then re-run this script"
echo "    (no CLEAN_WORKSPACE): the synced workspace and incremental build"
echo "    outputs are reused; only unfinished stages continue."
echo "    cd ${WORKDIR} && git pull --ff-only && INSTALL_DEPS=0 bash tools/build-bsp-klee-c-pure-on-vps.sh"
exit "${step_rc:-${diag_rc}}"
