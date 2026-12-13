import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import fastboot_ci


class FastbootCiTests(unittest.TestCase):
    def setUp(self):
        self.lock = fastboot_ci.load_json(fastboot_ci.LOCK_PATH)

    def manifest(self):
        root = ET.Element("manifest")
        for project in self.lock["projects"]:
            ET.SubElement(root, "project", path=project["path"], name=project["name"], revision=project["revision"])
        return root

    def test_lock_has_64_projects_and_pinned_removals(self):
        self.assertEqual(len(self.lock["projects"]), 64)
        self.assertEqual(
            self.lock["removed_aosp_paths"],
            ["build/kernel", "common", "prebuilts/clang/host/linux-x86", "prebuilts/kernel-build-tools"],
        )
        revisions = {item["path"]: item["revision"] for item in self.lock["projects"]}
        self.assertEqual(revisions["kernel-6.18"], "97e9d3501598a468fd5d823bf2113a3b64950951")
        self.assertEqual(revisions["prebuilts/clang/host/linux-x86"], "b089ae46f61ee1e9515dfeeada23b092d0bf8f5a")

    def test_exact_resolved_manifest_passes(self):
        self.assertEqual(set(fastboot_ci.check_resolved(self.lock, self.manifest())), {p["path"] for p in self.lock["projects"]})

    def test_floating_revision_fails(self):
        manifest = self.manifest()
        manifest.find("project").set("revision", "bsp-klee-c-oss")
        with self.assertRaises(ValueError):
            fastboot_ci.check_resolved(self.lock, manifest)

    def test_missing_and_extra_projects_fail(self):
        manifest = self.manifest()
        manifest.remove(manifest.find("project"))
        with self.assertRaises(ValueError):
            fastboot_ci.check_resolved(self.lock, manifest)
        manifest = self.manifest()
        ET.SubElement(manifest, "project", path="vendor/unexpected", name="unexpected", revision="a" * 40)
        with self.assertRaises(ValueError):
            fastboot_ci.check_resolved(self.lock, manifest)

    def test_default_config_validates_clean(self):
        cfg = fastboot_ci.load_json(fastboot_ci.CONFIG_PATH)
        self.assertEqual(fastboot_ci.validate_config(cfg), [])
        with tempfile.TemporaryDirectory() as temporary, mock.patch("fastboot_ci.subprocess.run") as run:
            root = Path(temporary) / "kernel"
            root.mkdir()
            evidence = Path(temporary) / "evidence"
            evidence.mkdir()
            with self.assertRaises(ValueError):
                fastboot_ci.package(root, evidence)
            run.assert_not_called()

    def test_sign_image_builds_hash_footer_command(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch("fastboot_ci._run") as run:
            fastboot_ci.sign_image(Path("avbtool.py"), Path("key.pem"), Path("boot.img"),
                                   "boot", 67108864, "SHA256_RSA4096", 0, 3, Path(temporary))
            command = run.call_args[0][0]
            self.assertIn("add_hash_footer", command)
            self.assertEqual(command[command.index("--partition_name") + 1], "boot")
            self.assertEqual(command[command.index("--rollback_index_location") + 1], "3")
            salt = command[command.index("--salt") + 1]
            self.assertEqual(len(salt), 64)
            self.assertTrue(all(ch in "0123456789abcdef" for ch in salt))

    def test_find_tool_downloads_mkbootimg_when_absent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = root / "bootimg-tools" / "mkbootimg.py"
            with mock.patch("fastboot_ci.fetch_mkbootimg_tools", return_value=expected) as fetch:
                self.assertEqual(fastboot_ci.find_tool(root, "mkbootimg.py"), expected)
                fetch.assert_called_once_with(root)

    def test_normalize_checkpoint_layouts(self):
        def build_checkpoint(base, nested):
            dist = base / "out" / "dist" if nested else base
            kernel_dir = dist / "kernel_device_modules-6.18" / "mgk_64_k66_kernel_aarch64.user"
            kernel_dir.mkdir(parents=True)
            (kernel_dir / "Image.lz4").write_bytes(b"fake kernel")
            (kernel_dir / "module.ko").write_bytes(b"fake module")

        for nested in (True, False):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "kernel"
                checkpoint = root / ".checkpoint"
                checkpoint.mkdir(parents=True)
                build_checkpoint(checkpoint, nested)
                evidence = Path(temporary) / "evidence"
                fastboot_ci.normalize_checkpoint(root, evidence)
                restored = root / "out" / "dist" / "kernel_device_modules-6.18" / "mgk_64_k66_kernel_aarch64.user" / "Image.lz4"
                self.assertTrue(restored.is_file())
                report = fastboot_ci.load_json(evidence / "checkpoint.json")
                self.assertEqual(report["file_count"], 2)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "kernel"
            checkpoint = root / ".checkpoint"
            checkpoint.mkdir(parents=True)
            staging = Path(temporary) / "staging"
            build_checkpoint(staging, False)
            import zipfile
            with zipfile.ZipFile(checkpoint / "kernel-test.zip", "w") as archive:
                for path in staging.rglob("*"):
                    if path.is_file():
                        archive.write(path, path.relative_to(staging))
            evidence = Path(temporary) / "evidence"
            fastboot_ci.normalize_checkpoint(root, evidence)
            restored = root / "out" / "dist" / "kernel_device_modules-6.18" / "mgk_64_k66_kernel_aarch64.user" / "Image.lz4"
            self.assertTrue(restored.is_file())

    def test_choose_checkpoint_prefers_newest_build(self):
        def artifact(name, created, run_id, expired=False):
            return {"name": name, "created_at": created, "expired": expired, "workflow_run": {"id": run_id}}

        artifacts = [
            artifact("kernel-202612120421", "2026-12-11T21:21:14Z", 48878299086),
            artifact("klee618-dist-111-1", "2026-12-12T00:00:00Z", 111),
            artifact("klee618-dist-222-1", "2026-12-13T00:00:00Z", 222),
            artifact("klee618-dist-333-1", "2026-12-14T00:00:00Z", 333, expired=True),
        ]
        self.assertEqual(fastboot_ci.choose_checkpoint(artifacts), ("klee618-dist-222-1", "222"))
        self.assertEqual(fastboot_ci.choose_checkpoint(artifacts[:1]), ("kernel-202612120421", "48878299086"))
        self.assertEqual(
            fastboot_ci.choose_checkpoint([]),
            (fastboot_ci.FIRST_BUILD_ARTIFACT, fastboot_ci.FIRST_BUILD_RUN_ID),
        )

    def test_list_artifacts_paginates(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(self.payload).encode()

        pages = [
            FakeResponse({"total_count": 2, "artifacts": [{"name": "a"}]}),
            FakeResponse({"total_count": 2, "artifacts": [{"name": "b"}]}),
        ]
        with mock.patch("fastboot_ci.urlopen", side_effect=pages):
            result = fastboot_ci.list_artifacts("KazeTheLight/android_manifest", "token")
        self.assertEqual([a["name"] for a in result], ["a", "b"])

    def test_stock_template_files_present(self):
        cfg = fastboot_ci.load_json(fastboot_ci.CONFIG_PATH)
        paths = [cfg["vendor_boot"]["dtb"], cfg["vendor_boot"]["bootconfig"], cfg["init_boot"]["ramdisk"], cfg["vendor_dlkm"]["modules_list"], cfg["vendor_dlkm"]["modules_load"], cfg["vendor_dlkm"]["protected_modules"]]
        paths += [entry["path"] for entry in cfg["vendor_boot"]["ramdisk_table"]]
        for rel in paths:
            path = fastboot_ci._template_file(cfg, rel)
            self.assertTrue(path.is_file() and path.stat().st_size > 0, rel)

    def test_make_init_boot_uses_ramdisk_only(self):
        cfg = fastboot_ci.load_json(fastboot_ci.CONFIG_PATH)
        with tempfile.TemporaryDirectory() as temporary, mock.patch("fastboot_ci._run") as run:
            out = Path(temporary) / "out"
            out.mkdir()
            result = fastboot_ci.make_init_boot(
                cfg, fastboot_ci.HERE / cfg["template_dir"], Path("mkbootimg.py"), out, Path(temporary)
            )
            command = run.call_args[0][0]
            self.assertEqual(result, out / "init_boot.img")
            self.assertIn("--ramdisk", command)
            self.assertNotIn("--kernel", command)
            self.assertEqual(command[command.index("-o") + 1], str(out / "init_boot.img"))

    def test_cpio_rebuild_replaces_modules(self):
        def entry(name, payload, mode=0o100644):
            return {"fields": [0, mode, 0, 0, 1, 0, len(payload), 0, 0, 0, 0, len(name) + 1, 0],
                    "name": name, "payload": payload}

        entries = [
            entry("lib/modules/a.ko", b"old-a"),
            entry("lib/libc.so", b"libc-bytes"),
            entry("TRAILER!!!", b"", mode=0),
        ]
        fastboot_ci.replace_cpio_modules(entries, {"a.ko": b"new-a-longer"})
        parsed = {e["name"]: e["payload"] for e in fastboot_ci.parse_cpio(fastboot_ci.build_cpio(entries))}
        self.assertEqual(parsed["lib/modules/a.ko"], b"new-a-longer")
        self.assertEqual(parsed["lib/libc.so"], b"libc-bytes")
        self.assertIn("TRAILER!!!", parsed)

    def test_lz4_legacy_decompress_literals(self):
        import struct as _struct

        raw = b"hello-cpio-world" * 4
        block = bytes([0xF0, len(raw) - 15]) + raw
        frame = b"\x02\x21\x4c\x18" + _struct.pack("<I", len(block)) + block + _struct.pack("<I", 0)
        self.assertEqual(fastboot_ci.lz4_legacy_decompress(frame), raw)

    def test_add_vendor_dlkm_avb_footer_command(self):
        cfg = fastboot_ci.load_json(fastboot_ci.CONFIG_PATH)
        with tempfile.TemporaryDirectory() as temporary, mock.patch("fastboot_ci._run") as run:
            image = Path(temporary) / "vendor_dlkm.img"
            command = fastboot_ci.add_vendor_dlkm_avb_footer(
                Path("avbtool.py"), image, cfg, Path(temporary)
            )
        self.assertEqual(run.call_count, 2)
        self.assertEqual(command[2:4], ["add_hashtree_footer", "--image"])
        self.assertIn("--do_not_generate_fec", command)
        self.assertIn("--partition_size", command)
        self.assertEqual(command[command.index("--partition_size") + 1], "18780160")
        self.assertIn("--salt", command)
        self.assertEqual(command[command.index("--salt") + 1], cfg["vendor_dlkm"]["avb"]["salt"])
        props = [command[i + 1] for i, arg in enumerate(command) if arg == "--prop"]
        self.assertTrue(any("os_version:17" in prop for prop in props))
        self.assertTrue(any("POCO/halcyon_klee/klee:17/CP2A.260605.016/eng.buxx:userdebug/release-keys" in prop for prop in props))
        self.assertEqual(run.call_args_list[1][0][0][2:4], ["verify_image", "--image"])

    def test_sign_image_none_omits_key(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch("fastboot_ci._run") as run:
            fastboot_ci.sign_image(Path("avbtool.py"), None, Path("vendor_boot.img"),
                                   "vendor_boot", 67108864, "NONE", 0, 0, Path(temporary))
            command = run.call_args[0][0]
            self.assertNotIn("--key", command)
            self.assertEqual(command[command.index("--algorithm") + 1], "NONE")

    def test_resolve_module_files_prefers_matching_vermagic(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            good_dir = root / "good"
            bad_dir = root / "bad"
            good_dir.mkdir()
            bad_dir.mkdir()
            (good_dir / "b.ko").write_bytes(b"B\x00vermagic=6.18-test SMP\x00")
            (good_dir / "a.ko").write_bytes(b"A-good\x00vermagic=6.18-test SMP\x00")
            (bad_dir / "a.ko").write_bytes(b"A-bad\x00vermagic=6.6-old SMP\x00")
            candidates = {
                "a.ko": [bad_dir / "a.ko", good_dir / "a.ko"],
                "b.ko": [good_dir / "b.ko"],
            }
            resolved = fastboot_ci.resolve_module_files(["a.ko", "b.ko"], candidates)
            self.assertEqual(resolved["a.ko"], good_dir / "a.ko")
            self.assertEqual(resolved["b.ko"], good_dir / "b.ko")

    def test_resolve_module_files_prefers_customer_install_tree(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_tree = root / "mgk_64_k66.user" / "drivers"
            customer = root / "mgk_64_k66_customer_modules_install.user"
            build_tree.mkdir(parents=True)
            customer.mkdir(parents=True)
            payload = b"M\x00vermagic=6.18-test SMP\x00"
            (build_tree / "m.ko").write_bytes(payload + b"build")
            (customer / "m.ko").write_bytes(payload + b"customer")
            candidates = {"m.ko": [customer / "m.ko", build_tree / "m.ko"]}
            resolved = fastboot_ci.resolve_module_files(["m.ko"], candidates)
            self.assertEqual(resolved["m.ko"], customer / "m.ko")

    def test_stage_vendor_dlkm_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            src = root / "src"
            src.mkdir()
            (src / "a.ko").write_bytes(b"module-a")
            (src / "b.ko").write_bytes(b"module-b")
            (src / "plat.ko").write_bytes(b"module-plat")
            staging = root / "staging"
            fastboot_ci.stage_vendor_dlkm_files(
                ["b.ko", "a.ko", "plat.ko"],
                ["b.ko", "a.ko", "plat.ko", "prot.ko"],
                {"a.ko": src / "a.ko", "b.ko": src / "b.ko", "plat.ko": src / "plat.ko"},
                staging,
                root,
                protected=["prot.ko"],
                boot_load_names=["plat.ko"],
            )
            self.assertEqual((staging / "lib/modules/a.ko").read_bytes(), b"module-a")
            self.assertEqual((staging / "lib/modules/b.ko").read_bytes(), b"module-b")
            self.assertEqual((staging / "lib/modules/plat.ko").read_bytes(), b"module-plat")
            self.assertEqual(
                (staging / "lib/modules/modules.load").read_text().splitlines(), ["b.ko", "a.ko"]
            )
            self.assertFalse((staging / "etc/modules.load.vendor_dlkm").exists())

    def test_plan_vendor_dlkm_rejects_dangling_load(self):
        with self.assertRaises(ValueError):
            fastboot_ci.plan_vendor_dlkm(["a.ko"], ["a.ko", "missing.ko"])

    def test_rewrite_modules_dep_prefixes_basenames(self):
        text = "kernel/drivers/x/a.ko: kernel/drivers/x/b.ko extra/c.ko\nkernel/drivers/x/b.ko:\n"
        rewritten = fastboot_ci.rewrite_modules_dep(text)
        self.assertEqual(
            rewritten,
            "/vendor/lib/modules/a.ko: /vendor/lib/modules/b.ko /vendor/lib/modules/c.ko\n"
            "/vendor/lib/modules/b.ko:\n",
        )

    def test_stage_inventories_and_redacts_private_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dist = root / "out/dist"
            dist.mkdir(parents=True)
            (dist / "Image.lz4").write_bytes(b"fake kernel image for inventory test")
            (dist / "module.ko").write_bytes(b"fake module")
            (dist / "mt6899.dtb").write_bytes(b"fake dtb")
            (dist / "signing_key.pem").write_bytes(b"not a real key")
            evidence = root / "evidence"
            report = fastboot_ci.stage(root, evidence)
            self.assertEqual(report["ko_count"], 1)
            self.assertEqual(report["kernel_candidates"], ["out/dist/Image.lz4"])
            pem = [item for item in report["files"] if item["path"].endswith(".pem")][0]
            self.assertEqual(pem["sha256"], "omitted_private_key")
            self.assertEqual(
                fastboot_ci.digest(dist / "Image.lz4"),
                hashlib.sha256(b"fake kernel image for inventory test").hexdigest(),
            )

    def test_overlay_is_pinned_to_kaze_forks(self):
        overlay = ET.parse(fastboot_ci.HERE / "local-manifest.xml").getroot()
        remote = overlay.find("remote")
        self.assertEqual(remote.get("fetch"), "https://github.com/KazeTheLight")
        self.assertEqual(len(overlay.findall("remove-project")), 4)
        for project in overlay.findall("project"):
            revision = project.get("revision")
            self.assertEqual(len(revision), 40, project.get("path"))
            self.assertTrue(all(ch in "0123456789abcdef" for ch in revision), project.get("path"))


if __name__ == "__main__":
    unittest.main()
