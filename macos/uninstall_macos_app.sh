#!/usr/bin/env bash
set -euo pipefail

UID_NUM="$(id -u)"
LAUNCH_DIR="$HOME/Library/LaunchAgents"
MONITOR_PLIST="$LAUNCH_DIR/com.chargewise.ai.monitor.plist"
MENUBAR_PLIST="$LAUNCH_DIR/com.chargewise.ai.menubar.plist"
INSTALL_APP="$HOME/Applications/ChargeWise.app"

/bin/launchctl bootout "gui/$UID_NUM" "$MONITOR_PLIST" 2>/dev/null || true
/bin/launchctl bootout "gui/$UID_NUM" "$MENUBAR_PLIST" 2>/dev/null || true
rm -f "$MONITOR_PLIST" "$MENUBAR_PLIST"
rm -rf "$INSTALL_APP"

echo "Removed ChargeWise AI LaunchAgents and ~/Applications/ChargeWise.app."
echo "Your recorded charging history and custom ringtone in backend/ were kept intact."
