#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
PYTHON_BIN="$BACKEND_DIR/.venv/bin/python"
MACOS_SRC="$ROOT_DIR/macos/ChargeWiseMenuBar.swift"
ICON_SRC="$ROOT_DIR/macos/GenerateIcon.swift"
OLD_BUILD_DIR="$ROOT_DIR/macos/build"
INSTALL_APP="$HOME/Applications/ChargeWise.app"
LAUNCH_DIR="$HOME/Library/LaunchAgents"
STATE_DIR="$HOME/.chargewise"
MONITOR_PLIST="$LAUNCH_DIR/com.chargewise.ai.monitor.plist"
MENUBAR_PLIST="$LAUNCH_DIR/com.chargewise.ai.menubar.plist"
UID_NUM="$(id -u)"
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "Error: Python virtualenv not found at $PYTHON_BIN"
  exit 1
fi

TMP_BUILD="$(mktemp -d /tmp/chargewise-build.XXXXXX)"
trap 'rm -rf "$TMP_BUILD"' EXIT

APP_BUNDLE="$TMP_BUILD/ChargeWise.app"
ICONSET_DIR="$TMP_BUILD/AppIcon.iconset"
ICON_1024="$TMP_BUILD/AppIcon_1024.png"

# Remove any old duplicate build folder inside the repo so Spotlight never indexes two copies
if [[ -d "$OLD_BUILD_DIR/ChargeWise.app" ]]; then
  "$LSREGISTER" -u "$OLD_BUILD_DIR/ChargeWise.app" 2>/dev/null || true
fi
rm -rf "$OLD_BUILD_DIR"

echo "1/5 Generating ChargeWise AI macOS app icon (AppIcon.icns)..."
mkdir -p "$APP_BUNDLE/Contents/MacOS" "$APP_BUNDLE/Contents/Resources" "$ICONSET_DIR" "$HOME/Applications" "$LAUNCH_DIR" "$STATE_DIR"
swiftc -O -framework Cocoa "$ICON_SRC" -o "$TMP_BUILD/genicon"
"$TMP_BUILD/genicon" "$ICON_1024"

for sz in 16 32 128 256 512; do
  sips -z "$sz" "$sz" "$ICON_1024" --out "$ICONSET_DIR/icon_${sz}x${sz}.png" >/dev/null
  double=$((sz * 2))
  sips -z "$double" "$double" "$ICON_1024" --out "$ICONSET_DIR/icon_${sz}x${sz}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET_DIR" -o "$APP_BUNDLE/Contents/Resources/AppIcon.icns"

# Save a reference copy of the 1024px icon inside macos/ (not a .app bundle)
cp "$ICON_1024" "$ROOT_DIR/macos/AppIcon.png"

echo "2/5 Compiling native macOS Menu Bar + Dashboard app (ChargeWise.app)..."
swiftc -O -framework Cocoa -framework SwiftUI "$MACOS_SRC" -o "$APP_BUNDLE/Contents/MacOS/ChargeWise"

cat > "$APP_BUNDLE/Contents/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>ChargeWise AI</string>
  <key>CFBundleDisplayName</key>
  <string>ChargeWise AI</string>
  <key>CFBundleIdentifier</key>
  <string>com.chargewise.ai.menubar</string>
  <key>CFBundleVersion</key>
  <string>1.0.0</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0</string>
  <key>CFBundleExecutable</key>
  <string>ChargeWise</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>LSUIElement</key>
  <true/>
</dict>
</plist>
EOF

echo "3/5 Installing single ChargeWise.app into ~/Applications/ ..."
rm -rf "$INSTALL_APP"
cp -R "$APP_BUNDLE" "$INSTALL_APP"
touch "$INSTALL_APP"
"$LSREGISTER" -f "$INSTALL_APP" 2>/dev/null || true

echo "4/5 Writing macOS LaunchAgents (auto-start at login, offline, no browser needed)..."
cat > "$MONITOR_PLIST" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.chargewise.ai.monitor</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PYTHON_BIN</string>
    <string>-m</string>
    <string>app.macos_daemon</string>
    <string>--interval</string>
    <string>15</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$BACKEND_DIR</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>ProcessType</key>
  <string>Background</string>
  <key>StandardOutPath</key>
  <string>$STATE_DIR/monitor.log</string>
  <key>StandardErrorPath</key>
  <string>$STATE_DIR/monitor.err.log</string>
</dict>
</plist>
EOF

cat > "$MENUBAR_PLIST" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.chargewise.ai.menubar</string>
  <key>ProgramArguments</key>
  <array>
    <string>$INSTALL_APP/Contents/MacOS/ChargeWise</string>
    <string>--background</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <false/>
  <key>LimitLoadToSessionType</key>
  <string>Aqua</string>
  <key>StandardOutPath</key>
  <string>$STATE_DIR/menubar.log</string>
  <key>StandardErrorPath</key>
  <string>$STATE_DIR/menubar.err.log</string>
</dict>
</plist>
EOF

echo "5/5 Reloading LaunchAgents into macOS..."
/bin/launchctl bootout "gui/$UID_NUM/com.chargewise.ai.monitor" 2>/dev/null || true
/bin/launchctl bootout "gui/$UID_NUM/com.chargewise.ai.menubar" 2>/dev/null || true
pkill -f "ChargeWise.app/Contents/MacOS/ChargeWise" 2>/dev/null || true
sleep 2
/bin/launchctl bootstrap "gui/$UID_NUM" "$MONITOR_PLIST"
/bin/launchctl bootstrap "gui/$UID_NUM" "$MENUBAR_PLIST"

echo ""
echo "Done! Only ONE ChargeWise.app is installed, with a custom AppIcon.icns:"
echo "  • $INSTALL_APP"
echo "  • Temporary build folder cleaned automatically so no duplicate appears in Apps/Spotlight."
