#!/bin/sh
# Builds grafit-<version>-1.src.rpm into the directory given as the first argument (used by COPR).
set -e
out=${1:?usage: build_srpm.sh <directory>}
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$(dirname "$0")/.."
ver=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' grafit/__init__.py)
[ -n "$ver" ] || { echo "no version in grafit/__init__.py"; exit 1; }
top=$(mktemp -d)
mkdir -p "$top/SOURCES" "$top/SPECS"
tar --exclude=./dist --exclude=./.git --exclude='__pycache__' --transform "s,^\.,grafit-$ver," \
  -czf "$top/SOURCES/grafit-$ver.tar.gz" .
# the source package is rebuilt elsewhere without our --define, so the version goes into the spec
{ echo "%global ver $ver"; cat packaging/grafit.spec; } > "$top/SPECS/grafit.spec"
rpmbuild -bs "$top/SPECS/grafit.spec" --define "_topdir $top" --define "dist %{nil}" >/dev/null
cp "$top"/SRPMS/*.src.rpm "$out/"
rm -rf "$top"
