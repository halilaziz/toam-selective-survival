#!/bin/bash
# Compiled SPM12 r7771 (the SPM developers' standalone build for the MATLAB Runtime R2018a), used instead of SPM12 r7771
# under MATLAB R2026a while the lab's MATLAB licence servers are down (qc_records/SPM_STANDALONE.md; Halil's decision of
# 2026-12-02). Runs one function-free script in the compiled SPM's 'script' mode: spm_standalone puts the extra
# arguments in the cell array `inputs` of the base workspace and evaluates the script's text there (spm.m, case 'run',
# deployed branch). Gentle: nice 19, ionice idle; the standalone is compiled single-threaded. Writes only inside $TOAM.
#   usage: spm_sa.sh <tag> <logfile> <script.m> [arguments for the script ...]
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../env.sh"
TAG=${1:?tag} LOG=${2:?log file} SCRIPT=${3:?script.m}; shift 3
in_toam() { case "$(readlink -m "$1")" in "$TOAM"/*) return 0 ;; *) return 1 ;; esac; }
SA=$TOAM/tools/spm12_r7771_standalone_R2018a/spm12   # spm12_r7771_Linux_R2018a.zip, sha256 ebf822e8...4a36
MCR=/misc/opt/mcr/v94                                # MATLAB Runtime R2018a (9.4.0.813654), lab install, read only
WD=$TOAM/tmp/spm_sa/$TAG                             # clean working folder: run_spm12.sh puts '.' first on LD_LIBRARY_PATH
for p in "$LOG" "$WD"; do in_toam "$p" || { echo "GUARD: refusing to write outside TOAM: $p" >&2; exit 90; }; done
[ -x "$SA/spm12" ] && [ -f "$SA/spm12.ctf" ] || { echo "no compiled SPM in $SA" >&2; exit 91; }
[ -f "$SCRIPT" ] || { echo "no script $SCRIPT" >&2; exit 92; }
[ -f "$MCR/VersionInfo.xml" ] || { echo "no MATLAB Runtime in $MCR" >&2; exit 93; }
mkdir -p "$WD" "$(dirname "$LOG")"
export MCR_CACHE_ROOT=$TOAM/tmp/mcr_spm_sa           # the Runtime unpacks the CTF here, not in $HOME or /tmp
mkdir -p "$MCR_CACHE_ROOT"
unset DISPLAY
cd "$WD" || exit 94
start=$(date +%s)
echo "$(date '+%F %T') $TAG host=$(hostname) script=$SCRIPT args=$*" >> "$LOG"
# glibc 2.44 refuses libraries that ask for an executable stack; allowed for this command only (as for segmentHA)
GLIBC_TUNABLES=glibc.rtld.execstack=2 nice -n 19 ionice -c 3 \
  "$SA/run_spm12.sh" "$MCR" script "$(readlink -m "$SCRIPT")" "$@" >> "$LOG" 2>&1
rc=$?
echo "$(date '+%F %T') $TAG host=$(hostname) rc=$rc elapsed_s=$(( $(date +%s) - start ))" | tee -a "$LOG"
exit $rc
