import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import zipfile


HERE = Path(__file__).resolve().parent
LOCK_PATH = HERE / "expected-projects.json"
CONFIG_PATH = HERE / "config.json"
REPO_LAUNCHER_URL = "https://gerrit.googlesource.com/git-repo/+/83eb32ef8758d5f89bdc7237b7513e40cadd1409/repo?format=TEXT"
REPO_LAUNCHER_SHA256 = "34adaa763e3e87cee4d19f426d77163e21c96e6a9aa2fd74b83b1854162b33c3"
PRIVATE_SUFFIXES = {".pem", ".key", ".p12", ".jks"}
AVB_REVISION = "761178607206f4cb2af79ed9eec52d8cbd814adb"
AVB_BASE_URL = f"https://android.googlesource.com/platform/external/avb/+/{AVB_REVISION}/"
AVB_FILES = {
    "avbtool.py": ("avbtool.py", "e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b"),
    "testkey_rsa4096.pem": ("test/data/testkey_rsa4096.pem", "6a224754880a57ab9cbd308267cd157d94cf05a1c8cb851aec4090e045d24121"),
}
MKBOOTIMG_REVISION = "d2bb0af5ba6d3198a3e99529c97eda1be0b5a093"
MKBOOTIMG_BASE_URL = f"https://android.googlesource.com/platform/system/tools/mkbootimg/+/{MKBOOTIMG_REVISION}/"
MKBOOTIMG_FILES = {
    "mkbootimg.py": ("mkbootimg.py", "37d84b3d162e0bc62e36c1f4e1c63c85ea0caa9f29be023eb2f8efe006ad948c"),
    "gki/generate_gki_certificate.py": ("gki/generate_gki_certificate.py", "1bb1feec68a13da18d581aa2c631798f86f6bc10b55d587b2dd31446a0f8a203"),
}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


def resources(root):
    disk_path = root if root.exists() else root.parent
    disk = shutil.disk_usage(disk_path)
    result = {
        "architecture": platform.machine(),
        "cpu_count": os.cpu_count(),
        "disk_free_bytes": disk.free,
        "disk_total_bytes": disk.total,
        "image_os": os.environ.get("ImageOS"),
        "image_version": os.environ.get("ImageVersion"),
    }
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        result["memory"] = "\n".join(
            line for line in meminfo.read_text().splitlines()
            if line.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:"))
        )
    return result


def fetch_launcher(evidence):
    path = evidence / "repo"
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == REPO_LAUNCHER_SHA256:
        # Resume: launcher downloaded by a previous run is still valid.
        path.chmod(0o755)
        return
    for attempt in range(3):
        try:
            with urlopen(REPO_LAUNCHER_URL, timeout=60) as response:
                raw = response.read(1024 * 1024)
            launcher = base64.b64decode(raw, validate=True)
            if hashlib.sha256(launcher).hexdigest() != REPO_LAUNCHER_SHA256:
                raise ValueError("Repo launcher SHA-256 mismatch")
            with path.open("wb") as output:
                output.write(launcher)
            path.chmod(0o755)
            return
        except (OSError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def bootstrap(root, evidence):
    # FASTBOOT_RESUME=1 (VPS script only) reuses an already-synced workspace
    # so an interrupted build continues without re-syncing or rebuilding
    # completed objects. Fresh CI runs never set it and keep the strict
    # new-workspace rule.
    if root.exists() and os.environ.get("FASTBOOT_RESUME") != "1":
        raise FileExistsError("Kernel workspace must be new; refusing to reuse or delete it")
    snapshot = resources(root)
    write_json(evidence / "runner-before-sync.json", snapshot)
    if snapshot["architecture"] not in ("x86_64", "AMD64"):
        raise ValueError("Pinned host tooling requires Linux x86-64")
    if snapshot["disk_free_bytes"] < 12 * 1024**3:
        raise ValueError("Less than 12 GiB free before sync; no cleanup or paid-runner fallback is automatic")
    fetch_launcher(evidence)
    for name in ("expected-projects.json", "config.json", "local-manifest.xml"):
        shutil.copyfile(HERE / name, evidence / name)
    lock = load_json(LOCK_PATH)
    write_json(evidence / "scope.json", {
        "milestone": "klee 6.18 fastboot packaging gate",
        "target_rom": "Halcyon Android 17",
        "aosp_manifest_revision": lock["aosp_manifest_revision"],
        "superproject_revision": lock["superproject_revision"],
        "repo_revision": lock["repo_revision"],
        "expected_projects": len(lock["projects"]),
        "removed_aosp_paths": lock["removed_aosp_paths"],
        "workflow_revision": os.environ.get("GITHUB_SHA"),
        "run_url": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}",
    })
    root.mkdir(parents=True, exist_ok=True)


def check_resolved(lock, manifest_root):
    projects = manifest_root.findall("project")
    actual = {}
    for item in projects:
        path = item.get("path") or item.get("name")
        if path in actual:
            raise ValueError(f"Duplicate resolved project: {path}")
        actual[path] = item
    expected = {item["path"]: item for item in lock["projects"]}
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        raise ValueError(f"Resolved project set mismatch; missing={missing} extra={extra}")
    for path, item in expected.items():
        if actual[path].get("name") != item["name"] or actual[path].get("revision") != item["revision"]:
            raise ValueError(f"Resolved name/revision mismatch: {path}")
    return expected


def gate(root, evidence):
    lock = load_json(LOCK_PATH)
    if git(root / ".repo/repo", "rev-parse", "HEAD") != lock["repo_revision"]:
        raise ValueError("Verified Repo revision differs from pinned release")
    expected = check_resolved(lock, ET.parse(evidence / "resolved-manifest.xml").getroot())
    records = []
    for path, item in sorted(expected.items()):
        actual = git(root / path, "rev-parse", "HEAD")
        if actual != item["revision"] or git(root / path, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Project HEAD mismatch or tracked changes: {path}")
        records.append({"path": path, "revision": actual, "source": item["source"]})
    write_json(evidence / "revision-gate.json", {"status": "passed", "projects": records})
    snapshot = resources(root)
    write_json(evidence / "runner-before-build.json", snapshot)
    if snapshot["disk_free_bytes"] < 8 * 1024**3:
        raise ValueError("Less than 8 GiB free after sync; build not attempted")


def copy_configs(root, evidence):
    configs = []
    out = root / "out"
    if out.is_dir():
        for index, path in enumerate(sorted(out.rglob(".config"))):
            if index == 20:
                break
            if path.is_file():
                name = f"kernel-config-{index}.txt"
                shutil.copyfile(path, evidence / name)
                configs.append({
                    "source": path.relative_to(root).as_posix(),
                    "file": name,
                    "sha256": digest(path),
                })
    write_json(evidence / "kernel-configs.json", configs)
    return configs


def stage(root, evidence):
    dist = root / "out/dist"
    if not dist.is_dir():
        raise ValueError("Build output out/dist not found")
    files = []
    kernel_candidates = []
    dtb_files = []
    ko_count = 0
    for path in sorted(dist.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if path.suffix.lower() in PRIVATE_SUFFIXES or path.name == "mtx_signing_key.pem":
            files.append({"path": rel, "bytes": path.stat().st_size, "sha256": "omitted_private_key"})
            continue
        files.append({"path": rel, "bytes": path.stat().st_size, "sha256": digest(path)})
        if path.name in ("Image.lz4", "Image.gz", "Image"):
            kernel_candidates.append(rel)
        if path.suffix == ".dtb":
            dtb_files.append(rel)
        if path.suffix == ".ko":
            ko_count += 1
    kernel_candidates.sort(key=lambda p: (0 if p.endswith("Image.lz4") else 1 if p.endswith("Image.gz") else 2, p))
    report = {
        "dist": "out/dist",
        "file_count": len(files),
        "ko_count": ko_count,
        "kernel_candidates": kernel_candidates,
        "dtb_files": dtb_files,
        "files": files,
    }
    write_json(evidence / "stage-report.json", report)
    copy_configs(root, evidence)
    return report


def _get(data, *keys):
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _template_file(cfg, rel):
    if not rel:
        return None
    path = Path(rel)
    if path.is_absolute():
        return path
    return HERE / cfg.get("template_dir", "template") / path


def validate_config(cfg):
    missing = []
    if cfg.get("ready") is not True:
        missing.append("ready=false: fill a real Halcyon template, then set ready=true")
    page = _get(cfg, "kernel", "page_size")
    if page not in (2048, 4096, 16384):
        missing.append("kernel.page_size must be 2048, 4096, or 16384")
    if _get(cfg, "kernel", "header_version") not in (2, 3, 4):
        missing.append("kernel.header_version must be 2, 3, or 4")
    for key in ("base", "kernel_offset", "ramdisk_offset", "os_version", "os_patch_level"):
        if _get(cfg, "kernel", key) is None:
            missing.append(f"kernel.{key}")
    boot_ramdisk = _get(cfg, "boot", "ramdisk")
    if boot_ramdisk and not _template_file(cfg, boot_ramdisk).exists():
        missing.append("boot.ramdisk template file")
    if _get(cfg, "vendor_boot", "header_version") not in (3, 4):
        missing.append("vendor_boot.header_version must be 3 or 4")
    table = _get(cfg, "vendor_boot", "ramdisk_table") or []
    if not table:
        missing.append("vendor_boot.ramdisk_table must list Halcyon vendor ramdisk fragments")
    for index, entry in enumerate(table):
        if entry.get("name") is None or not entry.get("type"):
            missing.append(f"vendor_boot.ramdisk_table[{index}] name/type")
        rel = entry.get("path")
        if not rel or not _template_file(cfg, rel).exists():
            missing.append(f"vendor_boot.ramdisk_table[{index}] file")
    vendor_dtb = _get(cfg, "vendor_boot", "dtb")
    if vendor_dtb and not _template_file(cfg, vendor_dtb).exists():
        missing.append("vendor_boot.dtb template file")
    for key in ("boot", "vendor_boot", "init_boot"):
        value = _get(cfg, "partition_sizes", key)
        if not isinstance(value, int) or value <= 0:
            missing.append(f"partition_sizes.{key}")
    if _get(cfg, "init_boot", "header_version") != 4:
        missing.append("init_boot.header_version must be 4")
    init_ramdisk = _get(cfg, "init_boot", "ramdisk")
    if not init_ramdisk or not _template_file(cfg, init_ramdisk).exists():
        missing.append("init_boot.ramdisk template file")
    for dlkm_key in ("modules_list", "modules_load", "protected_modules"):
        dlkm_file = _get(cfg, "vendor_dlkm", dlkm_key)
        if not dlkm_file or not _template_file(cfg, dlkm_file).exists():
            missing.append(f"vendor_dlkm.{dlkm_key} template file")
    dlkm_avb = _get(cfg, "vendor_dlkm", "avb") or {}
    if _get(cfg, "vendor_dlkm", "avb", "partition_name") != "vendor_dlkm":
        missing.append("vendor_dlkm.avb.partition_name must be vendor_dlkm")
    if not isinstance(_get(cfg, "vendor_dlkm", "avb", "partition_size"), int):
        missing.append("vendor_dlkm.avb.partition_size")
    if _get(cfg, "vendor_dlkm", "avb", "hash_algorithm") != "sha256":
        missing.append("vendor_dlkm.avb.hash_algorithm must be sha256 (stock Halcyon)")
    salt = _get(cfg, "vendor_dlkm", "avb", "salt") or ""
    if not re.fullmatch(r"[0-9a-fA-F]{64}", salt):
        missing.append("vendor_dlkm.avb.salt must be 64 hex chars (stock Halcyon salt)")
    if not _get(cfg, "vendor_dlkm", "avb", "fingerprint"):
        missing.append("vendor_dlkm.avb.fingerprint")
    if not _get(cfg, "vendor_dlkm", "avb", "os_version"):
        missing.append("vendor_dlkm.avb.os_version")
    mode = _get(cfg, "avb", "mode")
    if mode not in ("disabled_for_test", "signed"):
        missing.append("avb.mode must be disabled_for_test or signed")
    if mode == "signed":
        algorithm = _get(cfg, "avb", "signing", "algorithm")
        if not algorithm:
            missing.append("avb.signing.algorithm")
        source = _get(cfg, "avb", "signing", "source")
        if source == "aosp-testkey":
            if algorithm != "SHA256_RSA4096":
                missing.append("avb.signing.algorithm must be SHA256_RSA4096 for aosp-testkey")
            if _get(cfg, "avb", "signing", "key_path"):
                missing.append("avb.signing.key_path must be null when source is aosp-testkey")
        else:
            key_rel = _get(cfg, "avb", "signing", "key_path")
            if not key_rel or not _template_file(cfg, key_rel).exists():
                missing.append("avb.signing.key_path file (do not commit a real signing key)")
        for key in ("rollback_index_boot", "rollback_index_vendor_boot", "rollback_index_init_boot",
                    "rollback_index_location_boot", "rollback_index_location_vendor_boot",
                    "rollback_index_location_init_boot"):
            if not isinstance(_get(cfg, "avb", key), int):
                missing.append(f"avb.{key}")
    return missing


def find_tool(root, filename):
    direct = root / "tools/mkbootimg" / filename
    if direct.exists():
        return direct
    search_root = root / "prebuilts/kernel-build-tools"
    if search_root.exists():
        for path in search_root.rglob(filename):
            if path.is_file():
                return path
    if filename == "mkbootimg.py":
        return fetch_mkbootimg_tools(root)
    return None


def _run(command, cwd):
    subprocess.run(command, cwd=cwd, check=True)


def _lz4_block_decompress(src):
    out = bytearray()
    index = 0
    size = len(src)
    while index < size:
        token = src[index]
        index += 1
        literal_len = token >> 4
        if literal_len == 15:
            while True:
                extra = src[index]
                index += 1
                literal_len += extra
                if extra != 255:
                    break
        out += src[index:index + literal_len]
        index += literal_len
        if index >= size:
            break
        offset = src[index] | (src[index + 1] << 8)
        index += 2
        match_len = token & 15
        if match_len == 15:
            while True:
                extra = src[index]
                index += 1
                match_len += extra
                if extra != 255:
                    break
        match_len += 4
        start = len(out) - offset
        if offset >= match_len:
            out += out[start:start + match_len]
        else:
            pattern = bytes(out[start:start + offset])
            out += (pattern * ((match_len + offset - 1) // offset))[:match_len]
    return bytes(out)


def lz4_legacy_decompress(data):
    if data[:4] != b"\x02\x21\x4c\x18":
        raise ValueError("not an LZ4 legacy frame")
    out = bytearray()
    offset = 4
    while offset + 4 <= len(data):
        block_size = struct.unpack_from("<I", data, offset)[0]
        offset += 4
        if block_size == 0:
            break
        out += _lz4_block_decompress(data[offset:offset + block_size])
        offset += block_size
    return bytes(out)


def parse_cpio(data):
    entries = []
    offset = 0
    while offset + 110 <= len(data):
        if data[offset:offset + 6] != b"070701":
            raise ValueError("bad cpio newc magic")
        fields = [int(data[offset + 6 + i * 8:offset + 14 + i * 8], 16) for i in range(13)]
        filesize, namesize = fields[6], fields[11]
        cursor = offset + 110
        name = data[cursor:cursor + namesize - 1].decode("utf-8", "surrogateescape")
        cursor += namesize
        cursor = offset + ((cursor - offset + 3) // 4 * 4)
        payload = data[cursor:cursor + filesize]
        entries.append({"fields": fields, "name": name, "payload": payload})
        offset = cursor + ((filesize + 3) // 4 * 4)
        if name == "TRAILER!!!":
            break
    return entries


def build_cpio(entries):
    out = bytearray()
    for entry in entries:
        fields = list(entry["fields"])
        payload = entry["payload"]
        fields[6] = len(payload)
        name_bytes = entry["name"].encode("utf-8", "surrogateescape")
        fields[11] = len(name_bytes) + 1
        block = b"070701" + "".join(f"{value:08x}" for value in fields).encode() + name_bytes + b"\x00"
        block += b"\x00" * ((4 - len(block) % 4) % 4)
        out += block
        out += payload
        out += b"\x00" * ((4 - len(payload) % 4) % 4)
    return bytes(out)


def replace_cpio_modules(entries, replacements):
    replaced = 0
    for entry in entries:
        if entry["name"].endswith(".ko"):
            base = Path(entry["name"]).name
            if base not in replacements:
                raise ValueError(f"missing dist module for {entry['name']}")
            entry["payload"] = replacements[base]
            replaced += 1
    return replaced


def find_lz4(root):
    tool = find_tool(root, "lz4")
    if tool is not None and tool.is_file():
        return tool
    on_path = shutil.which("lz4")
    return Path(on_path) if on_path else None


def module_candidates(root, stage_report):
    candidates = {}
    for item in stage_report.get("files", []):
        rel = item["path"]
        if rel.endswith(".ko"):
            candidates.setdefault(Path(rel).name, []).append(root / rel)
    return candidates


def _module_vermagic(path):
    match = re.search(rb"vermagic=([^\x00]+)", Path(path).read_bytes())
    return match.group(1).decode("utf-8", "replace") if match else None


def _module_tier(path):
    text = str(path)
    if "mgk_64_k66_kernel_aarch64" in text:
        return 0
    if "customer_modules_install" in text:
        return 1
    if "mgk_64_k66.user/" in text or "mgk_64_k66.user\\" in text:
        return 2
    return 3


def find_strip(root):
    for name in ("aarch64-linux-gnu-strip", "llvm-strip", "strip"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def resolve_module_files(needed, candidates, kernel_dir=None):
    votes = {}
    for base in needed:
        paths = candidates.get(base, [])
        if len(paths) == 1:
            vermagic = _module_vermagic(paths[0])
            if vermagic:
                votes[vermagic] = votes.get(vermagic, 0) + 1
    expected = max(votes, key=votes.get) if votes else None
    resolved = {}
    for base in needed:
        paths = candidates.get(base, [])
        if not paths:
            raise ValueError(f"dist is missing vendor module {base}")
        if len({digest(path) for path in paths}) == 1:
            resolved[base] = paths[0]
            continue
        pool = paths
        if expected:
            matched = [path for path in pool if _module_vermagic(path) == expected]
            if matched:
                pool = matched
        if len({digest(path) for path in pool}) == 1:
            resolved[base] = pool[0]
            continue
        best_tier = min(_module_tier(path) for path in pool)
        tiered = [path for path in pool if _module_tier(path) == best_tier]
        if len({digest(path) for path in tiered}) == 1:
            resolved[base] = tiered[0]
            continue
        if kernel_dir is not None:
            under = [path for path in pool if str(path).startswith(str(kernel_dir))]
            if under and len({digest(path) for path in under}) == 1:
                resolved[base] = under[0]
                continue
        raise ValueError(f"ambiguous dist module {base}: multiple differing files")
    return resolved


def rebuild_platform_fragment(skeleton_path, candidates, out_path, root, kernel_dir=None):
    entries = parse_cpio(lz4_legacy_decompress(Path(skeleton_path).read_bytes()))
    needed = sorted({Path(entry["name"]).name for entry in entries if entry["name"].endswith(".ko")})
    resolved = resolve_module_files(needed, candidates, kernel_dir=kernel_dir)
    strip = find_strip(root)
    strip_dir = out_path.parent / "strip-tmp"
    strip_dir.mkdir(parents=True, exist_ok=True)
    replacements = {}
    for base, path in resolved.items():
        if strip is None:
            replacements[base] = Path(path).read_bytes()
            continue
        staged = strip_dir / base
        staged_data = Path(path).read_bytes()
        staged.write_bytes(staged_data)
        if staged_data[:4] == b"\x7fELF":
            _run([str(strip), "--strip-debug", str(staged)], root)
        replacements[base] = staged.read_bytes()
    shutil.rmtree(strip_dir, ignore_errors=True)
    replace_cpio_modules(entries, replacements)
    rebuilt = build_cpio(entries)
    lz4 = find_lz4(root)
    if lz4 is None:
        raise ValueError("lz4 tool not found (looked in kernel-build-tools prebuilts and PATH)")
    raw_path = out_path.with_suffix(".cpio")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(rebuilt)
    _run([str(lz4), "-l", "-z", "-f", "-q", str(raw_path), str(out_path)], root)
    check = {entry["name"]: entry["payload"] for entry in parse_cpio(lz4_legacy_decompress(out_path.read_bytes()))}
    for entry in entries:
        if entry["name"].endswith(".ko") and check.get(entry["name"]) != entry["payload"]:
            raise ValueError(f"rebuilt fragment verification failed for {entry['name']}")
    raw_path.unlink(missing_ok=True)
    return out_path


def fetch_pinned_file(base_url, remote_path, expected_sha, dest):
    if dest.exists():
        if digest(dest) == expected_sha:
            return dest
        raise ValueError(f"Pinned file hash mismatch (cached): {remote_path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = base_url + remote_path + "?format=TEXT"
    data = None
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                raw = response.read(4 * 1024 * 1024)
            data = base64.b64decode(raw, validate=True)
            break
        except (OSError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError(f"Pinned file SHA-256 mismatch: {remote_path}")
    dest.write_bytes(data)
    return dest


def fetch_avb_file(dest_name, tools_dir):
    remote_path, expected = AVB_FILES[dest_name]
    return fetch_pinned_file(AVB_BASE_URL, remote_path, expected, tools_dir / dest_name)


def fetch_mkbootimg_tools(root):
    tools_dir = root / "bootimg-tools"
    for dest_rel, (remote_path, expected) in MKBOOTIMG_FILES.items():
        fetch_pinned_file(MKBOOTIMG_BASE_URL, remote_path, expected, tools_dir / dest_rel)
    return tools_dir / "mkbootimg.py"


def find_erofs(root):
    found = shutil.which("mkfs.erofs")
    if found:
        return Path(found)
    return find_tool(root, "mkfs.erofs")


def _read_dlkm_names(path):
    names = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.append(Path(line).name)
    return names


def plan_vendor_dlkm(file_names, load_names, protected=(), boot_load_names=()):
    protected_set = {Path(name).name for name in protected}
    boot_load_set = {Path(name).name for name in boot_load_names}
    keep = []
    seen = set()
    for name in file_names:
        base = Path(name).name
        if base in protected_set or base in seen:
            continue
        seen.add(base)
        keep.append(base)
    keep_set = set(keep)
    load_final = []
    seen_load = set()
    for name in load_names:
        base = Path(name).name
        if base in protected_set or base in boot_load_set or base in seen_load:
            continue
        if base not in keep_set:
            raise ValueError(f"vendor_dlkm modules.load entry has no staged module: {base}")
        seen_load.add(base)
        load_final.append(base)
    return keep, load_final


def stage_vendor_dlkm_files(file_names, load_names, resolved, staging_dir, root, protected=(), boot_load_names=()):
    keep, load_final = plan_vendor_dlkm(file_names, load_names, protected, boot_load_names)
    modules_dir = Path(staging_dir) / "lib" / "modules"
    modules_dir.mkdir(parents=True, exist_ok=True)
    strip = find_strip(root)
    for name in keep:
        dest = modules_dir / name
        data = Path(resolved[name]).read_bytes()
        dest.write_bytes(data)
        if strip is not None and data[:4] == b"\x7fELF":
            _run([str(strip), "--strip-debug", str(dest)], root)
    (modules_dir / "modules.load").write_text("\n".join(load_final) + "\n", encoding="utf-8")
    return staging_dir


def find_depmod(root):
    found = shutil.which("depmod")
    if found:
        return Path(found)
    return find_tool(root, "depmod")


def rewrite_modules_dep(text, prefix="/vendor/lib/modules/"):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        lhs, rhs = line.split(":", 1)
        lhs_base = Path(lhs.strip()).name
        rhs_bases = [Path(token).name for token in rhs.split() if token.strip()]
        rendered = prefix + lhs_base + ":"
        if rhs_bases:
            rendered += " " + " ".join(prefix + base for base in rhs_bases)
        out.append(rendered)
    return "\n".join(out) + ("\n" if out else "")


def generate_dlkm_depmod(staging_dir, root, first_module_path):
    depmod = find_depmod(root)
    if depmod is None:
        raise ValueError("depmod not found (looked in PATH and kernel-build-tools prebuilts; CI installs kmod)")
    vermagic = _module_vermagic(first_module_path) or ""
    parts = vermagic.split()
    kver = parts[0] if parts else None
    if not kver or not re.fullmatch(r"[A-Za-z0-9._+\-]+", kver):
        raise ValueError(f"cannot derive kernel version for depmod from vermagic: {vermagic!r}")
    modules_dir = Path(staging_dir) / "lib" / "modules"
    dep_root = Path(staging_dir).parent / "vendor_dlkm_depmod"
    dep_mod_dir = dep_root / "lib" / "modules" / kver
    try:
        if dep_root.exists():
            shutil.rmtree(dep_root)
        dep_mod_dir.mkdir(parents=True)
        for ko in sorted(modules_dir.glob("*.ko")):
            link = dep_mod_dir / ko.name
            try:
                link.symlink_to(ko)
            except OSError:
                shutil.copy2(ko, link)
        _run([str(depmod), "-b", str(dep_root), kver], root)
        dep_text = (dep_mod_dir / "modules.dep").read_text(encoding="utf-8", errors="replace")
        (modules_dir / "modules.dep").write_text(rewrite_modules_dep(dep_text), encoding="utf-8")
        for alias_name in ("modules.alias", "modules.softdep"):
            src = dep_mod_dir / alias_name
            if src.exists():
                shutil.copy2(src, modules_dir / alias_name)
            else:
                (modules_dir / alias_name).write_text("", encoding="utf-8")
    finally:
        shutil.rmtree(dep_root, ignore_errors=True)
    return kver


def _dlkm_erofs_configs(staging_dir):
    staging_dir = Path(staging_dir)
    fs_lines = ["vendor_dlkm 0 0 0755"]
    fc_lines = ["/vendor_dlkm u:object_r:vendor_file:s0"]
    for dirpath, dirnames, filenames in os.walk(staging_dir):
        dirnames.sort()
        for dirname in dirnames:
            rel = (Path(dirpath) / dirname).relative_to(staging_dir).as_posix()
            fs_lines.append(f"vendor_dlkm/{rel} 0 0 0755")
            fc_lines.append(f"/vendor_dlkm/{rel.replace('.', chr(92) + '.')} u:object_r:vendor_file:s0")
        for filename in sorted(filenames):
            rel = (Path(dirpath) / filename).relative_to(staging_dir).as_posix()
            fs_lines.append(f"vendor_dlkm/{rel} 0 0 0644")
            if filename.endswith(".ko"):
                label = "vendor_kernel_modules"
            elif rel.startswith("etc/"):
                label = "vendor_configs_file"
            else:
                label = "vendor_file"
            fc_lines.append(f"/vendor_dlkm/{rel.replace('.', chr(92) + '.')} u:object_r:{label}:s0")
    return fs_lines, fc_lines


def _erofs_flag_supported(erofs, flag):
    try:
        result = subprocess.run([str(erofs), "--help"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return flag in (result.stdout + result.stderr)


def make_vendor_dlkm(cfg, template, root, stage_report, out, kernel_dir=None):
    dlkm_cfg = cfg["vendor_dlkm"]
    file_names = _read_dlkm_names(template / dlkm_cfg["modules_list"])
    load_names = _read_dlkm_names(template / dlkm_cfg["modules_load"])
    protected = _read_dlkm_names(template / dlkm_cfg["protected_modules"])
    boot_load_names = set()
    for entry in cfg.get("vendor_boot", {}).get("ramdisk_table", []):
        if entry.get("type") == 1 and entry.get("path"):
            fragment = template / entry["path"]
            if fragment.exists():
                frag_entries = parse_cpio(lz4_legacy_decompress(fragment.read_bytes()))
                for frag_entry in frag_entries:
                    if frag_entry["name"] == "lib/modules/modules.load":
                        boot_load_names = {
                            Path(line.strip()).name
                            for line in frag_entry["payload"].decode("utf-8", "replace").splitlines()
                            if line.strip() and not line.strip().startswith("#")
                        }
                        break
            break
    keep, _load_final = plan_vendor_dlkm(file_names, load_names, protected, boot_load_names)
    resolved = resolve_module_files(keep, module_candidates(root, stage_report), kernel_dir=kernel_dir)
    staging = out / "vendor_dlkm_root"
    fs_config_path = out / "vendor_dlkm_fs_config"
    fc_path = out / "vendor_dlkm_file_contexts"
    try:
        stage_vendor_dlkm_files(file_names, load_names, resolved, staging, root, protected, boot_load_names)
        generate_dlkm_depmod(staging, root, resolved[keep[0]])
        erofs = find_erofs(root)
        if erofs is None:
            raise ValueError("mkfs.erofs not found (looked in PATH and kernel-build-tools prebuilts)")
        fs_lines, fc_lines = _dlkm_erofs_configs(staging)
        fs_config_path.write_text("\n".join(fs_lines) + "\n", encoding="utf-8")
        fc_path.write_text("\n".join(fc_lines) + "\n", encoding="utf-8")
        command = [str(erofs), "-zlz4hc", "-T", str(dlkm_cfg.get("timestamp", 1230768000)),
                   "-U", str(dlkm_cfg.get("uuid", "a1b2c3d4-1234-4678-9abc-def012345678")),
                   "--mount-point=/vendor_dlkm"]
        if _erofs_flag_supported(erofs, "--fs-config-file"):
            command.append(f"--fs-config-file={fs_config_path}")
        if _erofs_flag_supported(erofs, "--file-contexts"):
            command.append(f"--file-contexts={fc_path}")
        target = out / "vendor_dlkm.img"
        command += [str(target), str(staging)]
        _run(command, root)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        fs_config_path.unlink(missing_ok=True)
        fc_path.unlink(missing_ok=True)
    return target


def add_vendor_dlkm_avb_footer(avbtool, image, cfg, root):
    """Append the stock-style AVB hashtree footer to the flattened vendor_dlkm erofs.

    Stock Halcyon vendor_dlkm.img uses a NONE-algorithm vbmeta with a sha256
    hashtree descriptor (no signing key), and the fstab entry in the vendor
    ramdisk mounts it with the `avb` flag at first_stage_mount.  Without this
    footer first-stage verification has nothing to check, which is the leading
    explanation for the system-boot failure while recovery stays healthy.
    FEC is explicitly disabled: the pinned avbtool needs an external `fec`
    binary that is not present in the CI runner, and FEC is not required for
    hashtree verification or first-stage mount.
    """
    avb_cfg = cfg["vendor_dlkm"]["avb"]
    command = [
        sys.executable, str(avbtool), "add_hashtree_footer",
        "--image", str(image),
        "--partition_name", avb_cfg["partition_name"],
        "--partition_size", str(avb_cfg["partition_size"]),
        "--hash_algorithm", avb_cfg["hash_algorithm"],
        "--salt", avb_cfg["salt"],
        "--prop", f"com.android.build.vendor_dlkm.os_version:{avb_cfg['os_version']}",
        "--prop", f"com.android.build.vendor_dlkm.fingerprint:{avb_cfg['fingerprint']}",
    ]
    if avb_cfg.get("do_not_generate_fec", True):
        command.append("--do_not_generate_fec")
    _run(command, root)
    # avbtool's verify_image resolves the payload by partition_name next to
    # the image; the file is already named vendor_dlkm.img in out/.
    _run([sys.executable, str(avbtool), "verify_image", "--image", str(image)], root)
    return command


def sign_image(avbtool, key, image, partition_name, partition_size, algorithm, rollback_index, rollback_location, cwd):
    salt = hashlib.sha256(f"klee-fastboot-{partition_name}".encode()).hexdigest()
    command = [
        sys.executable, str(avbtool), "add_hash_footer",
        "--image", str(image),
        "--partition_size", str(partition_size),
        "--partition_name", partition_name,
        "--algorithm", algorithm,
        "--rollback_index", str(rollback_index),
        "--rollback_index_location", str(rollback_location),
        "--salt", salt,
    ]
    if algorithm != "NONE":
        command += ["--key", str(key)]
    _run(command, cwd)


FIRST_BUILD_ARTIFACT = "kernel-202612120421"
FIRST_BUILD_RUN_ID = "48878299086"


def choose_checkpoint(artifacts):
    live = [a for a in artifacts if not a.get("expired")]

    def newest(prefix):
        candidates = [a for a in live if (a.get("name") or "").startswith(prefix)]
        if not candidates:
            return None
        best = max(candidates, key=lambda a: a.get("created_at") or "")
        return best["name"], str((best.get("workflow_run") or {}).get("id") or "")

    return newest("klee618-dist-") or newest("kernel-") or (FIRST_BUILD_ARTIFACT, FIRST_BUILD_RUN_ID)


def list_artifacts(repo, token):
    artifacts = []
    for page in range(1, 11):
        url = f"https://api.github.com/repos/{repo}/actions/artifacts?per_page=100&page={page}"
        request = Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urlopen(request, timeout=60) as response:
            data = json.loads(response.read())
        items = data.get("artifacts", [])
        artifacts.extend(items)
        if not items or len(artifacts) >= data.get("total_count", 0):
            break
    return artifacts


def select_checkpoint(root, evidence):
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise ValueError("GITHUB_TOKEN is required to select a checkpoint artifact")
    repo = os.environ.get("GITHUB_REPOSITORY", "KazeTheLight/android_manifest")
    artifact_name, run_id = choose_checkpoint(list_artifacts(repo, token))
    write_json(evidence / "checkpoint-choice.json", {
        "artifact_name": artifact_name,
        "run_id": run_id,
        "repo": repo,
    })
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"artifact_name={artifact_name}\nrun_id={run_id}\n")
    print(f"Selected checkpoint artifact {artifact_name} from run {run_id}")


def normalize_checkpoint(root, evidence):
    source = root / ".checkpoint"
    if not source.is_dir():
        raise ValueError(f"Checkpoint directory not found: {source}")
    for zip_path in sorted(source.glob("*.zip")):
        dest = source / (zip_path.stem + ".unpacked")
        dest.mkdir(parents=True, exist_ok=True)
        root_resolved = dest.resolve()
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                target_path = (dest / member.filename).resolve()
                if not str(target_path).startswith(str(root_resolved)):
                    raise ValueError(f"Unsafe zip member path: {member.filename}")
                archive.extract(member, dest)
    target = root / "out" / "dist"

    def has_kernel(path):
        return path.is_dir() and any(p.is_file() for p in path.rglob("Image.lz4"))

    def has_modules(path):
        return path.is_dir() and any(p.is_file() and p.suffix == ".ko" for p in path.rglob("*.ko"))

    hits = sorted(source.rglob("Image.lz4"))
    if not hits:
        raise ValueError("Checkpoint contains no Image.lz4 kernel image")
    candidates = [source / "out" / "dist", hits[0].parent.parent.parent, hits[0].parent.parent, source]
    dist_root = next((c for c in candidates if has_kernel(c) and has_modules(c)), None)
    if dist_root is None:
        raise ValueError("Checkpoint dist layout not recognized (expected out/dist with Image.lz4 and .ko files)")
    if target.exists() and any(target.iterdir()):
        raise ValueError(f"Refusing to overwrite existing dist output: {target}")
    shutil.copytree(dist_root, target, dirs_exist_ok=True)
    count = sum(1 for p in target.rglob("*") if p.is_file())
    write_json(evidence / "checkpoint.json", {
        "source_dist": str(dist_root),
        "target_dist": "out/dist",
        "file_count": count,
    })


def make_init_boot(cfg, template, mkbootimg, out, root):
    kernel_cfg = cfg["kernel"]
    init_cfg = cfg.get("init_boot", {})
    command = [
        sys.executable, str(mkbootimg),
        "--ramdisk", str(template / init_cfg["ramdisk"]),
        "--pagesize", str(kernel_cfg["page_size"]),
        "--os_version", str(kernel_cfg["os_version"]),
        "--os_patch_level", str(kernel_cfg["os_patch_level"]),
        "--header_version", str(init_cfg.get("header_version", kernel_cfg["header_version"])),
        "-o", str(out / "init_boot.img"),
    ]
    _run(command, root)
    return out / "init_boot.img"


def package(root, evidence, config_path=None):
    cfg = load_json(config_path or CONFIG_PATH)
    missing = validate_config(cfg)
    out = root / "out-fastboot"
    if missing:
        report = {"status": "blocked_missing_template", "missing": missing}
        write_json(evidence / "fastboot-report.json", report)
        print("Fastboot packaging blocked:\n- " + "\n- ".join(missing), file=sys.stderr)
        raise SystemExit(2)

    stage_report = load_json(evidence / "stage-report.json") if (evidence / "stage-report.json").exists() else stage(root, evidence)
    if not stage_report["kernel_candidates"]:
        raise ValueError("No kernel image candidate in out/dist")
    kernel = root / stage_report["kernel_candidates"][0]
    template = HERE / cfg.get("template_dir", "template")
    out.mkdir(parents=True, exist_ok=True)
    mkbootimg = find_tool(root, "mkbootimg.py")
    if mkbootimg is None:
        raise ValueError("mkbootimg.py not found in synced tree")
    kernel_cfg = cfg["kernel"]
    boot_cmd = [
        sys.executable, str(mkbootimg),
        "--kernel", str(kernel),
        "--pagesize", str(kernel_cfg["page_size"]),
        "--base", str(kernel_cfg["base"]),
        "--kernel_offset", str(kernel_cfg["kernel_offset"]),
        "--ramdisk_offset", str(kernel_cfg["ramdisk_offset"]),
        "--os_version", str(kernel_cfg["os_version"]),
        "--os_patch_level", str(kernel_cfg["os_patch_level"]),
        "--header_version", str(kernel_cfg["header_version"]),
        "-o", str(out / "boot.img"),
    ]
    if cfg.get("boot", {}).get("ramdisk"):
        boot_cmd += ["--ramdisk", str(template / cfg["boot"]["ramdisk"])]
    for flag, key in (("--second_offset", "second_offset"), ("--tags_offset", "tags_offset"), ("--dtb_offset", "dtb_offset")):
        if kernel_cfg.get(key) is not None:
            boot_cmd += [flag, str(kernel_cfg[key])]
    if kernel_cfg.get("include_dtb") and stage_report["dtb_files"]:
        boot_cmd += ["--dtb", str(root / stage_report["dtb_files"][0])]
    _run(boot_cmd, root)

    vendor_cmd = [
        sys.executable, str(mkbootimg),
        "--vendor_boot", str(out / "vendor_boot.img"),
        "--header_version", str(cfg["vendor_boot"]["header_version"]),
        "--pagesize", str(kernel_cfg["page_size"]),
        "--base", str(kernel_cfg["base"]),
        "--kernel_offset", str(kernel_cfg["kernel_offset"]),
        "--ramdisk_offset", str(kernel_cfg["ramdisk_offset"]),
        "--tags_offset", str(kernel_cfg["tags_offset"]),
        "--dtb_offset", str(kernel_cfg["dtb_offset"]),
    ]
    if cfg["vendor_boot"].get("dtb"):
        vendor_cmd += ["--dtb", str(template / cfg["vendor_boot"]["dtb"])]
    if cfg["vendor_boot"].get("cmdline"):
        vendor_cmd += ["--vendor_cmdline", cfg["vendor_boot"]["cmdline"]]
    ramdisk_types = {0: "none", 1: "platform", 2: "recovery", 3: "dlkm"}
    platform_entry = next((e for e in cfg["vendor_boot"]["ramdisk_table"] if e.get("type") == 1), None)
    rebuilt_platform = None
    if platform_entry is not None:
        rebuilt_platform = rebuild_platform_fragment(
            template / platform_entry["path"],
            module_candidates(root, stage_report),
            out / "platform_rebuilt.cpio.lz4",
            root,
            kernel_dir=kernel.parent,
        )
    for entry in cfg["vendor_boot"]["ramdisk_table"]:
        frag_type = ramdisk_types.get(entry.get("type"), str(entry.get("type")))
        fragment = rebuilt_platform if (entry.get("type") == 1 and rebuilt_platform is not None) else template / entry["path"]
        vendor_cmd += [
            "--ramdisk_type", frag_type,
            "--ramdisk_name", entry.get("name") or "",
            "--vendor_ramdisk_fragment", str(fragment),
        ]
    if cfg["vendor_boot"].get("bootconfig"):
        vendor_cmd += ["--vendor_bootconfig", str(template / cfg["vendor_boot"]["bootconfig"])]
    if cfg["vendor_boot"].get("board_id") is not None:
        vendor_cmd += ["--board_id", str(cfg["vendor_boot"]["board_id"])]
    _run(vendor_cmd, root)
    if rebuilt_platform is not None:
        rebuilt_platform.unlink(missing_ok=True)

    make_init_boot(cfg, template, mkbootimg, out, root)
    make_vendor_dlkm(cfg, template, root, stage_report, out, kernel_dir=kernel.parent)

    avb_cfg = cfg.get("avb", {})
    status = "packaged_test_only_unsigned"
    avb_info = {"mode": avb_cfg.get("mode")}
    if avb_cfg.get("mode") == "signed":
        tools_dir = root / "avb-tools"
        avbtool = fetch_avb_file("avbtool.py", tools_dir)
        key_source = _get(cfg, "avb", "signing", "source")
        if key_source == "aosp-testkey":
            key = fetch_avb_file("testkey_rsa4096.pem", tools_dir)
        else:
            key = template / cfg["avb"]["signing"]["key_path"]
        algorithm = cfg["avb"]["signing"]["algorithm"]
        rollbacks = {
            "boot": (_get(cfg, "avb", "rollback_index_boot"), _get(cfg, "avb", "rollback_index_location_boot")),
            "vendor_boot": (_get(cfg, "avb", "rollback_index_vendor_boot"), _get(cfg, "avb", "rollback_index_location_vendor_boot")),
            "init_boot": (_get(cfg, "avb", "rollback_index_init_boot"), _get(cfg, "avb", "rollback_index_location_init_boot")),
        }
        for partition, (rollback_index, rollback_location) in rollbacks.items():
            part_algorithm = algorithm if partition == "boot" else "NONE"
            part_key = key if partition == "boot" else None
            sign_image(avbtool, part_key, out / f"{partition}.img", partition,
                       cfg["partition_sizes"][partition], part_algorithm,
                       rollback_index, rollback_location, root)
        add_vendor_dlkm_avb_footer(avbtool, out / "vendor_dlkm.img", cfg, root)
        status = "packaged_aosp_testkey_signed" if key_source == "aosp-testkey" else "packaged_signed"
        avb_info = {"mode": "signed", "boot_algorithm": algorithm,
                    "vendor_init_algorithm": "NONE",
                    "vendor_dlkm": "sha256_hashtree_footer_none_no_fec",
                    "source": key_source or "key_path",
                    "avb_revision": AVB_REVISION, "key_sha256": digest(key)}

    images = []
    for name in ("boot.img", "vendor_boot.img", "init_boot.img"):
        path = out / name
        size = path.stat().st_size
        limit = cfg["partition_sizes"][name.removesuffix(".img")]
        if size > limit:
            raise ValueError(f"{name} size {size} exceeds partition size {limit}")
        images.append({"name": name, "bytes": size, "sha256": digest(path)})
    dlkm_path = out / "vendor_dlkm.img"
    images.append({"name": "vendor_dlkm.img", "bytes": dlkm_path.stat().st_size, "sha256": digest(dlkm_path)})
    report = {"status": status, "images": images, "avb": avb_info}
    write_json(evidence / "fastboot-report.json", report)
    return report


def diagnostics(root, evidence):
    write_json(evidence / "runner-final.json", resources(root))
    if not (evidence / "kernel-configs.json").exists():
        copy_configs(root, evidence)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        phase = (evidence / "phase.txt").read_text().strip() if (evidence / "phase.txt").exists() else "not started"
        fastboot = ""
        report_path = evidence / "fastboot-report.json"
        if report_path.exists():
            fastboot = f" Fastboot status: `{load_json(report_path).get('status')}`."
        with open(summary, "a", encoding="utf-8") as output:
            output.write(f"## Klee 6.18 fastboot CI\n\nLast phase: `{phase}`.{fastboot}\n\n")
            output.write("Sync/build/packaging gate only. A packaged result is unsigned unless explicitly reported otherwise; compile/package success does not prove recovery, Android boot, or Halcyon compatibility.\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("bootstrap", "gate", "stage", "package", "diagnostics", "normalize-checkpoint", "select-checkpoint"))
    args = parser.parse_args()
    root = Path(os.environ["KERNEL_ROOT"])
    evidence = Path(os.environ["EVIDENCE_DIR"])
    evidence.mkdir(parents=True, exist_ok=True)
    actions = {
        "bootstrap": bootstrap,
        "gate": gate,
        "stage": stage,
        "package": package,
        "diagnostics": diagnostics,
        "normalize-checkpoint": normalize_checkpoint,
        "select-checkpoint": select_checkpoint,
    }
    try:
        actions[args.command](root, evidence)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"CI gate failed: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
