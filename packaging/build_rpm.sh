#!/bin/sh
# Builds dist/grafit-<version>-1.noarch.rpm; the version comes from grafit/__init__.py.
set -e
cd "$(dirname "$0")/.."
ver=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' grafit/__init__.py)
[ -n "$ver" ] || { echo "no version in grafit/__init__.py"; exit 1; }
top=$(mktemp -d)
rpmbuild -bb packaging/grafit.spec --define "_topdir $top" --define "srcroot $(pwd)" \
  --define "ver $ver" --define "dist %{nil}" >/dev/null
rm -rf dist
mkdir -p dist
cp "$top"/RPMS/noarch/*.rpm dist/
rm -rf "$top"
ls dist
