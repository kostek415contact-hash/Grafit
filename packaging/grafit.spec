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
Recommends: libsecret
Recommends: python3-pywhispercpp
Obsoletes:  kod-lokalny < 1.0

%description
Natywna aplikacja do pracy z kodem i lokalnym modelem przez llama-server.

%install
mkdir -p %{buildroot}/usr/share/grafit/grafit/window %{buildroot}/usr/bin
mkdir -p %{buildroot}/usr/share/applications %{buildroot}/usr/share/icons/hicolor/scalable/apps
install -m 644 %{srcroot}/grafit/*.py %{buildroot}/usr/share/grafit/grafit/
install -m 644 %{srcroot}/grafit/window/*.py %{buildroot}/usr/share/grafit/grafit/window/
install -m 644 %{srcroot}/CHANGELOG.md %{srcroot}/CHANGELOG.en.md %{buildroot}/usr/share/grafit/
mkdir -p %{buildroot}/usr/share/grafit/docs
install -m 644 %{srcroot}/docs/*.md %{buildroot}/usr/share/grafit/docs/
install -m 755 %{srcroot}/packaging/grafit %{buildroot}/usr/bin/grafit
install -m 644 %{srcroot}/packaging/grafit.desktop %{buildroot}/usr/share/applications/
install -m 644 %{srcroot}/packaging/grafit.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/

%files
/usr/bin/grafit
/usr/share/grafit
/usr/share/applications/grafit.desktop
/usr/share/icons/hicolor/scalable/apps/grafit.svg
