# klee 7.3: build and QEMU test

Sources are the `experimental-7.3` branches of the three repositories. The workflow builds the kernel, every klee driver and the vendor
modules with plain make, checks symbols and the KCFI types of the tracepoint probes, packs the images and boots them in QEMU.
QEMU has none of the phone's hardware: UFS, display, modem, Wi-Fi and the scheduler modules are not covered.
