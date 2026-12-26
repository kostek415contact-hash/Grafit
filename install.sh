#!/bin/sh
# Installs Grafit for the current user (no root). Run again to overwrite with newer files.
set -e
src=$(cd "$(dirname "$0")" && pwd)
app="$HOME/.local/share/grafit/app"
python3 -c 'import PyQt6' 2>/dev/null || { echo "Brakuje PyQt6: sudo dnf install python3-pyqt6"; exit 1; }
mkdir -p "$app" "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/scalable/apps"
if [ "$src" != "$app" ]; then
  rm -rf "$app/grafit"
  cp -r "$src/grafit" "$app/"
  rm -rf "$app/docs"
  cp -r "$src/docs" "$app/"
  cp "$src/CHANGELOG.md" "$src/CHANGELOG.en.md" "$app/"
  if [ -f "$src/LICENSE" ]; then cp "$src/LICENSE" "$app/"; fi
  cp "$src/install.sh" "$src/README.md" "$src/README.pl.md" "$src/ROADMAP.md" "$app/"
fi
cat > "$HOME/.local/bin/grafit" <<LAUNCH
#!/bin/sh
exec python3 -c 'import sys; sys.path.insert(0, "$app"); from grafit.__main__ import main; sys.exit(main())' "\$@"
LAUNCH
chmod +x "$HOME/.local/bin/grafit"
cat > "$HOME/.local/share/applications/grafit.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Grafit
Comment=Kodowanie z lokalnym modelem AI
Exec=$HOME/.local/bin/grafit %f
Icon=grafit
Terminal=false
Categories=Development;
DESK
cat > "$HOME/.local/share/icons/hicolor/scalable/apps/grafit.svg" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect width="128" height="128" rx="28" fill="#242424"/><path d="M64 20 102 42v44L64 108 26 86V42Z" fill="none" stroke="#6f8fb0" stroke-width="9" stroke-linejoin="round"/><path d="M82 52H56a12 12 0 0 0-12 12 12 12 0 0 0 12 12h24V64H64" fill="none" stroke="#e4e4e4" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/></svg>
SVG
echo "Zainstalowano Grafit. Znajdziesz go w menu aplikacji (lub komenda: grafit)."
