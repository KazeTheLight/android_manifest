cd ~/k73; . ./env.sh; mkdir -p m/arch/arm64/configs m/certs; C=$DM/kernel/configs
KCONFIG_CONFIG=m/.config k/scripts/kconfig/merge_config.sh -m -r k/arch/arm64/configs/gki_defconfig $DM/arch/arm64/configs/mgk_64_k66_defconfig "$@" $C/sign.config > mcfg.out 2>&1
{ echo CONFIG_LOCALVERSION=\"-K-One-Kernel\"; cat klee73.config; } >> m/.config; cp $C/mtk_signing_key.x509 m/certs/signing_key.x509; mk -s olddefconfig 2>&1 | tail -5
