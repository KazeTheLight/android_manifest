# klee kernel skills

What we learned while bringing Linux 6.18, 7.3 and 7.4 up on the POCO X8 Pro (klee, MT6899), written as agent skills.

| Skill | For |
|---|---|
| [klee-bringup](klee-bringup/SKILL.md) | order of work, references, rules for the phone |
| [klee-hidden-breaks](klee-hidden-breaks/SKILL.md) | faults that compile but fail on the phone |
| [klee-build-test](klee-build-test/SKILL.md) | build, pack, binary checks, QEMU |
| [klee-device-debug](klee-device-debug/SKILL.md) | logs, hangs, black screen, download mode loop |
| [klee-root-lkm](klee-root-lkm/SKILL.md) | KernelSU module for a self-built kernel |
| [klee-linux-7.3](klee-linux-7.3/SKILL.md) | 7.3.11, the stable kernel: state, fixes to keep, numbers to compare with |
| [klee-sideload](klee-sideload/SKILL.md) | zip that installs a kernel from recovery |
| [klee-boot-speed](klee-boot-speed/SKILL.md) | measure boot, battery and speed, and what is worth changing |

## Install

Copy the folders to `~/.claude/skills/`:

```sh
git clone -b skills --single-branch https://github.com/KazeTheLight/android_manifest klee-skills
cp -r klee-skills/klee-* ~/.claude/skills/
```

General kernel skills by another author, not copied here: <https://github.com/vlxlxlv/kernel-skills>.

Build steps and the list of changes for 7.3 are on the branch
[`experimental-7.3`](https://github.com/KazeTheLight/android_manifest/tree/experimental-7.3), those for 7.4 and the tools on
[`experimental-7.4`](https://github.com/KazeTheLight/android_manifest/tree/experimental-7.4). The longer 6.18 notes are in `docs/` on the branch `kernel/bsp-klee-c-oss`.
