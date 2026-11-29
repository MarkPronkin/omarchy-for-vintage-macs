#!/bin/bash
set -eu
kernel_dir=$1
case $(<"$kernel_dir/include/config/kernel.release") in
  7.2.*) ;;
  7.3.*)
    cp hda_local-7.3.h hda_local.h
    cp hda_auto_parser-7.3.h hda_auto_parser.h
    ;;
  *) exit 1 ;;
esac
flags=()
if grep -qx CONFIG_CC_IS_CLANG=y "$kernel_dir/.config"; then
  flags+=(LLVM=1)
fi
exec make -C "$kernel_dir" M="$PWD" "${flags[@]}" modules
