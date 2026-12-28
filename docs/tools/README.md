# Tools

| File | Use |
|---|---|
| `tpsrc.py` | Finds pairs of tracepoint name and probe in the sources, compares the KCFI hash of the built probe with the tracepoint. `BEDA` = mismatch |
| `tpcek.py` | The same from tables inside the built modules. `MANUAL` = registered in a way it cannot follow, look by hand |
| `expdb-table.py DUMP...` | One line per boot from a dump of `expdb`: accepted by the preloader or not, and the reset registers |

The first two expect our build directory: sources in `~/klee/src`, the kernel build in `~/klee/t/art`, packed modules in `~/klee/t/pack`. Change the paths at the end of the files for another layout.
