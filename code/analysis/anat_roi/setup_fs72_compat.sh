#!/bin/bash
# Builds $TOAM/tools/fs72_compat (idempotent; writes nothing else). fs_segha.sge uses it to run FreeSurfer 7.2.0
# segmentHA_T1.sh on openSUSE Tumbleweed hosts (milner, hebb) without changing any FreeSurfer binary, atlas or argument:
#   lib/libncurses.so.5  symlink to the host's /lib64/libncurses.so.6. Only MCRv84's libmwservices.so needs
#                        libncurses.so.5, and it references no ncurses symbol versions (checked with objdump -p on
#                        milner, 2026-11-25), so its unversioned symbols bind to ncurses 6. ncurses only serves the
#                        MATLAB command line; the segmentation does not use it.
#   bin/run_segmentSubjectT1_autoEstimateAlveusML.sh
#                        FreeSurfer's launcher with two lines changed: exe_dir points back to $FREESURFER_HOME/bin
#                        (the copy lives elsewhere), and MCR_CACHE_ROOT is $TOAM/tmp/mcr/MCR_<random> instead of
#                        /tmp/MCR_<random>, so nothing is written to the host's /tmp. segmentHA_T1.sh calls the
#                        launcher by name, so the copy is used when this bin/ is first on PATH.
# usage (on the server): TOAM=/analysis/halilaziz/halil/TOAM bash code/analysis/anat_roi/setup_fs72_compat.sh
set -euo pipefail
source "${TOAM:?set TOAM}/code/env.sh"
FSH=/misc/opt/freesurfer7.2
C=$TOAM/tools/fs72_compat
case "$C" in /analysis/halilaziz/halil/TOAM/tools/fs72_compat) ;; *) echo "refusing to write outside TOAM: $C"; exit 9 ;; esac
mkdir -p "$C/lib" "$C/bin"
[ -e /lib64/libncurses.so.6 ] || { echo "no /lib64/libncurses.so.6 on $(hostname)"; exit 2; }
ln -sfn /lib64/libncurses.so.6 "$C/lib/libncurses.so.5"
O=$FSH/bin/run_segmentSubjectT1_autoEstimateAlveusML.sh
R=$C/bin/run_segmentSubjectT1_autoEstimateAlveusML.sh
sed -e 's|^exe_dir=`dirname "$0"`$|exe_dir="$FREESURFER_HOME/bin"|' \
    -e 's|echo "/tmp/MCR_${RANDOMNUMBER}/"|echo "${TOAM:?}/tmp/mcr/MCR_${RANDOMNUMBER}/"|' "$O" > "$R.new"
n=$(diff "$O" "$R.new" | grep -c '^[<>]' || true)
[ "$n" -eq 4 ] || { echo "expected exactly 2 changed lines, diff has $n"; diff "$O" "$R.new"; rm -f "$R.new"; exit 3; }
mv -f "$R.new" "$R"; chmod 755 "$R"
diff "$O" "$R" || true
ls -l "$C/lib" "$C/bin"
echo "fs72_compat ready on $(hostname)"
