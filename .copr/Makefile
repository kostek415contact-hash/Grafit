# COPR builds the source package with this ("make srpm"), then builds the RPM from it.
srpm:
	command -v rpmbuild >/dev/null || dnf -y install rpm-build tar gzip
	sh packaging/build_srpm.sh "$(outdir)"
