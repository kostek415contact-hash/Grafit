# Built from the checkout (build_rpm.sh defines srcroot) or from the source package made by .copr/Makefile.
%global src %{?srcroot}%{!?srcroot:.}

Name:       grafit
Version:    %{ver}
Release:    1
Summary:    Lekka aplikacja do kodowania z lokalnym AI (llama-server)
License:    GPL-3.0-or-later
BuildArch:  noarch
Requires:   python3 >= 3.10
Requires:   python3-pyqt6
Recommends: python3-pyqt6-webengine
Recommends: bubblewrap
Recommends: git
Recommends: poppler-utils
Recommends: libsecret
Recommends: python3-pywhispercpp
Obsoletes:  kod-lokalny < 1.0
%if 0%{!?srcroot:1}
Source0:    grafit-%{ver}.tar.gz
%endif

%description
Natywna aplikacja do pracy z kodem i lokalnym modelem przez llama-server.

%prep
%if 0%{!?srcroot:1}
%setup -q
%endif

%install
mkdir -p %{buildroot}/usr/share/grafit/grafit %{buildroot}/usr/bin
mkdir -p %{buildroot}/usr/share/applications %{buildroot}/usr/share/icons/hicolor/scalable/apps
# every package of grafit/, with its data files
(cd %{src}/grafit && find . -type f \( -name '*.py' -o -name '*.json' \) -exec install -D -m 644 {} %{buildroot}/usr/share/grafit/grafit/{} \;)
install -m 644 %{src}/LICENSE %{src}/CHANGELOG.md %{src}/CHANGELOG.en.md %{buildroot}/usr/share/grafit/
mkdir -p %{buildroot}/usr/share/grafit/docs
install -m 644 %{src}/docs/*.md %{buildroot}/usr/share/grafit/docs/
install -m 755 %{src}/packaging/grafit %{buildroot}/usr/bin/grafit
install -m 644 %{src}/packaging/grafit.desktop %{buildroot}/usr/share/applications/
install -m 644 %{src}/packaging/grafit.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/

%files
/usr/bin/grafit
/usr/share/grafit
/usr/share/applications/grafit.desktop
/usr/share/icons/hicolor/scalable/apps/grafit.svg
