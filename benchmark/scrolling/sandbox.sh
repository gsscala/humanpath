#!/bin/sh
# Run a third-party generator without network access. Only work/ is writable and the rest
# of the home directory is hidden. Needs bubblewrap (bwrap) and a virtual environment at
# work/env:
#   benchmark/scrolling/sandbox.sh ghost-cursor adserp
set -eu
here=$(cd "$(dirname "$0")" && pwd)
source=$(cd "${SOURCE:-$here/../../src}" && pwd)
python=$(readlink -f "$here/work/env/bin/python")
interpreter=$(dirname "$(dirname "$python")")
exec bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --ro-bind /etc /etc --proc /proc --dev /dev \
    --tmpfs /tmp --tmpfs /home \
    --ro-bind "$interpreter" "$interpreter" \
    --ro-bind "$source" "$source" --ro-bind "$here" "$here" \
    --bind "$here/work" "$here/work" \
    --setenv PATH /usr/bin --setenv HOME /tmp \
    --setenv PYTHONDONTWRITEBYTECODE 1 --setenv PYTHONPATH "$source" \
    --setenv OMP_NUM_THREADS "${THREADS:-2}" \
    "$here/work/env/bin/python" "$here/run.py" "$@"
