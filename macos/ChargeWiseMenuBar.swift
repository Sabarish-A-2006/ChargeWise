import Cocoa
import Foundation
import SwiftUI

struct PercentageAlarm: Codable, Identifiable, Equatable {
    let id: String
    let label: String
    let target_percentage: Int
    let is_active: Bool
    let device_id: String?
}

struct ActiveAlarm: Codable, Equatable {
    let id: String
    let title: String
    let message: String
    let ringing: Bool?
}

struct DaemonStatus: Codable, Equatable {
    let updated_at: String?
    let device_name: String?
    let model_name: String?
    let os_platform: String?
    let battery_percentage: Double?
    let is_charging: Bool?
    let power_plugged: Bool?
    let battery_health_pct: Double?
    let battery_condition: String?
    let cycle_count: Int?
    let design_capacity_mah: Int?
    let full_charge_capacity_mah: Int?
    let current_capacity_mah: Int?
    let voltage_mv: Double?
    let amperage_ma: Double?
    let power_watts: Double?
    let temperature_c: Double?
    let time_remaining_minutes: Int?
    let target_percentage: Int?
    let prediction_eta_minutes: Double?
    let alarm_enabled: Bool?
    let alarm_sound: String?
    let alarm_volume: Double?
    let custom_alarm_filename: String?
    let percentage_alarms: [PercentageAlarm]?
    let active_alarm: ActiveAlarm?
    let is_ringing: Bool?
}

final class ChargeWiseStore: ObservableObject {
    @Published var status: DaemonStatus?
    @Published var newAlarmPct: Double = 85
    @Published var newAlarmLabel: String = ""

    private let stateDir = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".chargewise")
    private var statusURL: URL { stateDir.appendingPathComponent("status.json") }
    private var controlURL: URL { stateDir.appendingPathComponent("control.json") }
    private var timer: Timer?

    init() {
        refresh()
        timer = Timer.scheduledTimer(withTimeInterval: 2.5, repeats: true) { [weak self] _ in
            self?.refresh()
        }
    }

    func refresh() {
        guard let data = try? Data(contentsOf: statusURL),
              let decoded = try? JSONDecoder().decode(DaemonStatus.self, from: data) else {
            return
        }
        DispatchQueue.main.async {
            self.status = decoded
        }
    }

    func sendCommand(_ payload: [String: Any]) {
        try? FileManager.default.createDirectory(at: stateDir, withIntermediateDirectories: true)
        guard let data = try? JSONSerialization.data(withJSONObject: payload, options: [.prettyPrinted]) else { return }
        let tmp = controlURL.appendingPathExtension("tmp")
        try? data.write(to: tmp)
        _ = try? FileManager.default.replaceItemAt(controlURL, withItemAt: tmp)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.9) { [weak self] in
            self?.refresh()
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) { [weak self] in
            self?.refresh()
        }
    }

    func addPercentageAlarm() {
        let pct = max(10, min(100, Int(newAlarmPct.rounded())))
        let trimmed = newAlarmLabel.trimmingCharacters(in: .whitespacesAndNewlines)
        sendCommand([
            "action": "add_alarm",
            "target_percentage": pct,
            "label": trimmed.isEmpty ? "Unplug at \(pct)%" : trimmed
        ])
        newAlarmLabel = ""
    }

    static func formatDuration(_ minutes: Int?) -> String {
        guard let m = minutes, m > 0 else { return "—" }
        let h = m / 60
        let rem = m % 60
        return h > 0 ? "\(h)h \(rem)m" : "\(rem)m"
    }
}

// Brand colors matching ChargeWise AI dark palette
private let cwBg = Color(red: 8/255, green: 11/255, blue: 16/255)
private let cwCard = Color(red: 21/255, green: 30/255, blue: 39/255)
private let cwCardAlt = Color(red: 16/255, green: 23/255, blue: 32/255)
private let cwAccent = Color(red: 163/255, green: 255/255, blue: 104/255)
private let cwTeal = Color(red: 54/255, green: 214/255, blue: 181/255)
private let cwWarn = Color(red: 255/255, green: 184/255, blue: 77/255)
private let cwDanger = Color(red: 255/255, green: 93/255, blue: 112/255)
private let cwText = Color(red: 244/255, green: 247/255, blue: 250/255)
private let cwMuted = Color(red: 137/255, green: 149/255, blue: 163/255)

struct BatteryRingView: View {
    let percentage: Double
    let targetPercentage: Int
    let isCharging: Bool
    let subtitle: String

    var body: some View {
        let clamped = max(0, min(100, percentage))
        let targetAngle = Angle.degrees((Double(targetPercentage) / 100.0) * 360.0 - 90.0)
        ZStack {
            Circle()
                .stroke(Color.white.opacity(0.08), lineWidth: 14)

            Circle()
                .trim(from: 0, to: clamped / 100.0)
                .stroke(
                    AngularGradient(
                        gradient: Gradient(colors: [cwAccent, cwTeal, cwAccent]),
                        center: .center
                    ),
                    style: StrokeStyle(lineWidth: 14, lineCap: .round)
                )
                .rotationEffect(.degrees(-90))
                .animation(.easeOut(duration: 0.6), value: clamped)

            // Target notch marker on ring
            GeometryReader { geo in
                let r = min(geo.size.width, geo.size.height) / 2.0
                let cx = geo.size.width / 2.0
                let cy = geo.size.height / 2.0
                let x = cx + CGFloat(cos(targetAngle.radians)) * r
                let y = cy + CGFloat(sin(targetAngle.radians)) * r
                Circle()
                    .fill(cwBg)
                    .overlay(Circle().stroke(cwWarn, lineWidth: 2.5))
                    .frame(width: 11, height: 11)
                    .position(x: x, y: y)
            }

            VStack(spacing: 4) {
                if isCharging {
                    HStack(spacing: 4) {
                        Image(systemName: "bolt.fill")
                            .font(.system(size: 10, weight: .bold))
                        Text("CHARGING")
                            .font(.system(size: 9, weight: .bold))
                    }
                    .foregroundColor(cwAccent)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(cwAccent.opacity(0.14))
                    .clipShape(Capsule())
                }
                Text("\(Int(clamped.rounded()))%")
                    .font(.system(size: 38, weight: .bold, design: .monospaced))
                    .foregroundColor(cwText)
                Text(subtitle)
                    .font(.system(size: 11, weight: .medium))
                    .foregroundColor(cwMuted)
            }
        }
        .frame(width: 170, height: 170)
    }
}

struct StatCard: View {
    let icon: String
    let iconColor: Color
    let title: String
    let value: String
    let detail: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: icon)
                    .font(.system(size: 11, weight: .semibold))
                    .foregroundColor(iconColor)
                Text(title)
                    .font(.system(size: 11, weight: .medium))
                    .foregroundColor(cwMuted)
            }
            Text(value)
                .font(.system(size: 18, weight: .bold, design: .monospaced))
                .foregroundColor(cwText)
                .lineLimit(1)
                .minimumScaleFactor(0.75)
            Text(detail)
                .font(.system(size: 10))
                .foregroundColor(cwMuted)
                .lineLimit(1)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(cwCard)
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(0.07), lineWidth: 1))
        .cornerRadius(14)
    }
}

struct DashboardView: View {
    @ObservedObject var store: ChargeWiseStore
    let openWebAction: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                // Header
                HStack(alignment: .center) {
                    HStack(spacing: 12) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 12)
                                .fill(cwCard)
                                .overlay(RoundedRectangle(cornerRadius: 12).stroke(cwAccent.opacity(0.35), lineWidth: 1))
                                .frame(width: 42, height: 42)
                            Image(systemName: "bolt.fill")
                                .font(.system(size: 19, weight: .bold))
                                .foregroundStyle(LinearGradient(colors: [cwAccent, cwTeal], startPoint: .top, endPoint: .bottom))
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 8) {
                                Text("ChargeWise AI")
                                    .font(.system(size: 20, weight: .bold))
                                    .foregroundColor(cwText)
                                Text("OFFLINE NATIVE")
                                    .font(.system(size: 9, weight: .bold))
                                    .foregroundColor(cwAccent)
                                    .padding(.horizontal, 7)
                                    .padding(.vertical, 2)
                                    .background(cwAccent.opacity(0.14))
                                    .clipShape(Capsule())
                            }
                            if let s = store.status {
                                Text("\(s.device_name ?? "Connected Mac") · \(s.model_name ?? "") · \(s.os_platform ?? "")")
                                    .font(.system(size: 12))
                                    .foregroundColor(cwMuted)
                            } else {
                                Text("Waiting for background monitor daemon…")
                                    .font(.system(size: 12))
                                    .foregroundColor(cwMuted)
                            }
                        }
                    }

                    Spacer()

                    HStack(spacing: 8) {
                        Button(action: { store.sendCommand(["action": "poll_now"]) }) {
                            Label("Read Now", systemImage: "arrow.clockwise")
                                .font(.system(size: 12, weight: .semibold))
                        }
                        .buttonStyle(.bordered)
                        .tint(cwTeal)

                        Button(action: { store.sendCommand(["action": "toggle_mute"]) }) {
                            let enabled = store.status?.alarm_enabled ?? true
                            Label(enabled ? "Sound On" : "Muted", systemImage: enabled ? "speaker.wave.2.fill" : "speaker.slash.fill")
                                .font(.system(size: 12, weight: .semibold))
                        }
                        .buttonStyle(.bordered)
                        .tint((store.status?.alarm_enabled ?? true) ? cwAccent : cwWarn)
                    }
                }

                if let s = store.status {
                    // Active / unread alarm banner
                    if let active = s.active_alarm {
                        HStack(alignment: .top, spacing: 12) {
                            Image(systemName: "bell.badge.fill")
                                .font(.system(size: 20))
                                .foregroundColor(cwAccent)
                                .padding(.top, 2)
                            VStack(alignment: .leading, spacing: 4) {
                                Text(active.title)
                                    .font(.system(size: 14, weight: .bold))
                                    .foregroundColor(cwText)
                                Text(active.message)
                                    .font(.system(size: 12))
                                    .foregroundColor(cwMuted)
                                HStack(spacing: 8) {
                                    Button("Stop & Dismiss") {
                                        store.sendCommand(["action": "dismiss_alarm", "notification_id": active.id])
                                    }
                                    .buttonStyle(.borderedProminent)
                                    .tint(cwAccent)
                                    .foregroundColor(cwBg)

                                    Button("Snooze 5m") {
                                        store.sendCommand(["action": "snooze", "notification_id": active.id, "minutes": 5])
                                    }
                                    .buttonStyle(.bordered)

                                    Button("Snooze 10m") {
                                        store.sendCommand(["action": "snooze", "notification_id": active.id, "minutes": 10])
                                    }
                                    .buttonStyle(.bordered)
                                }
                                .padding(.top, 4)
                            }
                            Spacer()
                        }
                        .padding(14)
                        .background(cwAccent.opacity(0.10))
                        .overlay(RoundedRectangle(cornerRadius: 14).stroke(cwAccent.opacity(0.4), lineWidth: 1))
                        .cornerRadius(14)
                    }

                    // Hero row: Ring + 4 Real Hardware Cards
                    HStack(spacing: 16) {
                        VStack(spacing: 12) {
                            let stateLabel: String = {
                                if s.is_charging ?? false {
                                    if let eta = s.prediction_eta_minutes, eta > 0 {
                                        return "ETA \(ChargeWiseStore.formatDuration(Int(eta.rounded())))"
                                    }
                                    return "Target \(s.target_percentage ?? 80)%"
                                }
                                if !(s.power_plugged ?? false), let rem = s.time_remaining_minutes, rem > 0 {
                                    return "\(ChargeWiseStore.formatDuration(rem)) left"
                                }
                                return (s.power_plugged ?? false) ? "AC Connected" : "On Battery"
                            }()

                            BatteryRingView(
                                percentage: s.battery_percentage ?? 0,
                                targetPercentage: s.target_percentage ?? 80,
                                isCharging: s.is_charging ?? false,
                                subtitle: stateLabel
                            )

                            if let w = s.power_watts {
                                Text(String(format: "Power Flow: %+.2f W", w))
                                    .font(.system(size: 11, weight: .semibold, design: .monospaced))
                                    .foregroundColor(w >= 0 ? cwAccent : cwTeal)
                            }
                        }
                        .padding(20)
                        .background(cwCard)
                        .overlay(RoundedRectangle(cornerRadius: 16).stroke(Color.white.opacity(0.07), lineWidth: 1))
                        .cornerRadius(16)

                        VStack(spacing: 12) {
                            HStack(spacing: 12) {
                                StatCard(
                                    icon: "heart.fill",
                                    iconColor: cwTeal,
                                    title: "Battery Health",
                                    value: s.battery_health_pct != nil ? "\(Int(s.battery_health_pct!.rounded()))%" : "N/A",
                                    detail: "Condition: \(s.battery_condition ?? "N/A")"
                                )
                                StatCard(
                                    icon: "arrow.2.circlepath",
                                    iconColor: cwAccent,
                                    title: "Cycle Count",
                                    value: s.cycle_count != nil ? "\(s.cycle_count!)" : "N/A",
                                    detail: "Reported by battery controller"
                                )
                            }
                            HStack(spacing: 12) {
                                let elecVal = (s.voltage_mv != nil && s.amperage_ma != nil)
                                    ? String(format: "%.2f V · %d mA", s.voltage_mv! / 1000.0, Int(s.amperage_ma!.rounded()))
                                    : "N/A"
                                StatCard(
                                    icon: "bolt.circle.fill",
                                    iconColor: cwWarn,
                                    title: "Electrical",
                                    value: elecVal,
                                    detail: (s.amperage_ma ?? 0) < 0 ? "Discharging current" : "Charging current"
                                )
                                let capVal = (s.full_charge_capacity_mah != nil && s.design_capacity_mah != nil)
                                    ? "\(s.full_charge_capacity_mah!) / \(s.design_capacity_mah!) mAh"
                                    : "N/A"
                                StatCard(
                                    icon: "cpu.fill",
                                    iconColor: cwTeal,
                                    title: "Capacity",
                                    value: capVal,
                                    detail: s.temperature_c != nil ? String(format: "Temp: %.1f°C", s.temperature_c!) : "Temp: Not reported by OS"
                                )
                            }
                        }
                    }

                    // Target Charge Level + Ringtone Row
                    HStack(alignment: .top, spacing: 16) {
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                Text("Target Charge Alert")
                                    .font(.system(size: 14, weight: .semibold))
                                    .foregroundColor(cwText)
                                Spacer()
                                Text("\(s.target_percentage ?? 80)%")
                                    .font(.system(size: 18, weight: .bold, design: .monospaced))
                                    .foregroundColor(cwAccent)
                            }
                            Text("Triggers your alarm automatically when charging reaches this percentage.")
                                .font(.system(size: 11))
                                .foregroundColor(cwMuted)
                            HStack(spacing: 6) {
                                ForEach([70, 75, 80, 85, 90, 95, 100], id: \.self) { t in
                                    let active = (s.target_percentage ?? 80) == t
                                    Button(action: {
                                        store.sendCommand(["action": "set_target", "target_percentage": t])
                                    }) {
                                        Text("\(t)%")
                                            .font(.system(size: 11, weight: .bold, design: .monospaced))
                                            .frame(maxWidth: .infinity)
                                            .padding(.vertical, 6)
                                            .background(active ? cwAccent : cwCardAlt)
                                            .foregroundColor(active ? cwBg : cwText)
                                            .cornerRadius(8)
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(16)
                        .background(cwCard)
                        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(0.07), lineWidth: 1))
                        .cornerRadius(14)

                        VStack(alignment: .leading, spacing: 10) {
                            Text("Alarm Ringtone")
                                .font(.system(size: 14, weight: .semibold))
                                .foregroundColor(cwText)
                            Text(s.custom_alarm_filename ?? (s.alarm_sound ?? "pulse_chime"))
                                .font(.system(size: 12, weight: .medium, design: .monospaced))
                                .foregroundColor(cwTeal)
                                .lineLimit(1)
                                .truncationMode(.middle)
                            Text("Volume: \(Int(((s.alarm_volume ?? 0.75) * 100).rounded()))% · Native macOS speakers (afplay)")
                                .font(.system(size: 11))
                                .foregroundColor(cwMuted)
                            HStack(spacing: 8) {
                                Button(action: { store.sendCommand(["action": "test_alarm"]) }) {
                                    Label("Test Ringtone", systemImage: "play.fill")
                                        .font(.system(size: 12, weight: .semibold))
                                }
                                .buttonStyle(.borderedProminent)
                                .tint(cwAccent)
                                .foregroundColor(cwBg)

                                if s.is_ringing ?? false {
                                    Button(action: { store.sendCommand(["action": "stop_alarm"]) }) {
                                        Label("Stop", systemImage: "stop.fill")
                                            .font(.system(size: 12, weight: .semibold))
                                    }
                                    .buttonStyle(.bordered)
                                    .tint(cwDanger)
                                }
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(16)
                        .background(cwCard)
                        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(0.07), lineWidth: 1))
                        .cornerRadius(14)
                    }

                    // Percentage Alarms Manager
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Text("Percentage Alarms")
                                .font(.system(size: 15, weight: .semibold))
                                .foregroundColor(cwText)
                            Spacer()
                            Text("\((s.percentage_alarms ?? []).filter { $0.is_active }.count) active")
                                .font(.system(size: 11, design: .monospaced))
                                .foregroundColor(cwMuted)
                        }

                        // Add new alarm inline
                        HStack(spacing: 10) {
                            Text("\(Int(store.newAlarmPct.rounded()))%")
                                .font(.system(size: 14, weight: .bold, design: .monospaced))
                                .foregroundColor(cwAccent)
                                .frame(width: 44)
                            Slider(value: $store.newAlarmPct, in: 10...100, step: 1)
                                .tint(cwAccent)
                                .frame(width: 150)
                            TextField("Label (e.g. Unplug charger)", text: $store.newAlarmLabel)
                                .textFieldStyle(.roundedBorder)
                            Button("Add Alarm") {
                                store.addPercentageAlarm()
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(cwTeal)
                            .foregroundColor(cwBg)
                        }

                        let alarms = s.percentage_alarms ?? []
                        if alarms.isEmpty {
                            Text("No custom percentage alarms yet. Add one above (e.g. 80%, 85%, 90%).")
                                .font(.system(size: 12))
                                .foregroundColor(cwMuted)
                                .padding(.vertical, 6)
                        } else {
                            ForEach(alarms) { alarm in
                                HStack(spacing: 12) {
                                    Text("\(alarm.target_percentage)%")
                                        .font(.system(size: 14, weight: .bold, design: .monospaced))
                                        .foregroundColor(cwAccent)
                                        .frame(width: 52)
                                        .padding(.vertical, 6)
                                        .background(cwAccent.opacity(0.14))
                                        .cornerRadius(8)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(alarm.label)
                                            .font(.system(size: 13, weight: .semibold))
                                            .foregroundColor(cwText)
                                        Text("Rings once when charging reaches \(alarm.target_percentage)%, re-arms on unplug")
                                            .font(.system(size: 10))
                                            .foregroundColor(cwMuted)
                                    }
                                    Spacer()
                                    Toggle("", isOn: Binding(
                                        get: { alarm.is_active },
                                        set: { _ in
                                            store.sendCommand(["action": "toggle_alarm_item", "alarm_id": alarm.id])
                                        }
                                    ))
                                    .labelsHidden()
                                    .toggleStyle(.switch)
                                    .tint(cwAccent)

                                    Button(action: {
                                        store.sendCommand(["action": "delete_alarm", "alarm_id": alarm.id])
                                    }) {
                                        Image(systemName: "trash")
                                            .foregroundColor(cwDanger)
                                    }
                                    .buttonStyle(.plain)
                                }
                                .padding(10)
                                .background(cwCardAlt)
                                .cornerRadius(10)
                            }
                        }
                    }
                    .padding(16)
                    .background(cwCard)
                    .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(0.07), lineWidth: 1))
                    .cornerRadius(14)

                    // Footer
                    HStack {
                        Text("Runs 100% locally on your Mac — no website or internet required.")
                            .font(.system(size: 11))
                            .foregroundColor(cwMuted)
                        Spacer()
                        Button("Open Full Web Analytics (Optional)") {
                            openWebAction()
                        }
                        .buttonStyle(.link)
                        .foregroundColor(cwTeal)
                    }
                } else {
                    VStack(spacing: 10) {
                        ProgressView()
                        Text("Connecting to ChargeWise offline monitor daemon…")
                            .font(.system(size: 13))
                            .foregroundColor(cwMuted)
                    }
                    .frame(maxWidth: .infinity, minHeight: 260)
                }
            }
            .padding(22)
        }
        .frame(minWidth: 720, idealWidth: 820, maxWidth: .infinity, minHeight: 580, idealHeight: 700, maxHeight: .infinity)
        .background(cwBg)
        .preferredColorScheme(.dark)
    }
}

class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var statusItem: NSStatusItem!
    private var dashboardWindow: NSWindow?
    private let store = ChargeWiseStore()
    private var timer: Timer?

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        updateStatusBar()
        timer = Timer.scheduledTimer(withTimeInterval: 2.5, repeats: true) { [weak self] _ in
            self?.updateStatusBar()
        }

        // Open dashboard immediately when clicked directly (not when auto-started at login with --background)
        let launchedInBackground = CommandLine.arguments.contains("--background")
        if !launchedInBackground {
            showDashboard()
        }
    }

    // Fired whenever user clicks ChargeWise in Applications, Spotlight, or Apps launcher while already running!
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showDashboard()
        return true
    }

    @objc func showDashboard() {
        store.refresh()
        if dashboardWindow == nil {
            let initialSize = NSSize(width: 820, height: 700)
            let view = DashboardView(store: store, openWebAction: { [weak self] in
                self?.openWebDashboard()
            })
            let hosting = NSHostingController(rootView: view)
            hosting.sizingOptions = []
            hosting.preferredContentSize = initialSize
            hosting.view.frame = NSRect(origin: .zero, size: initialSize)
            hosting.view.translatesAutoresizingMaskIntoConstraints = true
            hosting.view.autoresizingMask = [.width, .height]

            let win = NSWindow(
                contentRect: NSRect(origin: .zero, size: initialSize),
                styleMask: [.titled, .closable, .miniaturizable, .resizable],
                backing: .buffered,
                defer: false
            )
            win.title = "ChargeWise AI — Battery Dashboard"
            win.contentViewController = hosting
            win.setContentSize(initialSize)
            win.contentMinSize = NSSize(width: 720, height: 580)
            win.minSize = NSSize(width: 720, height: 608)
            win.backgroundColor = NSColor(red: 8/255, green: 11/255, blue: 16/255, alpha: 1.0)
            win.appearance = NSAppearance(named: .darkAqua)
            win.isRestorable = false
            win.isReleasedWhenClosed = false
            win.delegate = self
            win.center()
            dashboardWindow = win
        } else if let win = dashboardWindow, (win.frame.width < 600 || win.frame.height < 400) {
            win.setContentSize(NSSize(width: 820, height: 700))
            win.center()
        }
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
        dashboardWindow?.makeKeyAndOrderFront(nil)
        if let win = dashboardWindow {
            fputs("Dashboard frame=\(win.frame) content=\(win.contentLayoutRect)\n", stderr)
            fflush(stderr)
        }
    }

    func windowWillClose(_ notification: Notification) {
        if let win = notification.object as? NSWindow, win === dashboardWindow {
            NSApp.setActivationPolicy(.accessory)
        }
    }

    private func updateStatusBar() {
        guard let button = statusItem.button else { return }
        if let s = store.status, let pct = s.battery_percentage {
            let pctInt = Int(pct.rounded())
            let charging = s.is_charging ?? false
            let ringing = s.is_ringing ?? false
            let muted = !(s.alarm_enabled ?? true)

            let symbolName: String
            if ringing {
                symbolName = "bell.badge.fill"
            } else if charging {
                symbolName = "battery.100percent.bolt"
            } else if pctInt >= 80 {
                symbolName = "battery.100percent"
            } else if pctInt >= 50 {
                symbolName = "battery.75percent"
            } else if pctInt >= 25 {
                symbolName = "battery.50percent"
            } else {
                symbolName = "battery.25percent"
            }

            if let img = NSImage(systemSymbolName: symbolName, accessibilityDescription: "ChargeWise AI") {
                img.isTemplate = true
                button.image = img
                button.imagePosition = .imageLeading
            }
            button.title = ringing ? " ALARM" : (muted ? " \(pctInt)% ⊘" : " \(pctInt)%")
        } else {
            if let img = NSImage(systemSymbolName: "bolt.circle", accessibilityDescription: "ChargeWise AI") {
                img.isTemplate = true
                button.image = img
                button.imagePosition = .imageLeading
            }
            button.title = " CW"
        }

        statusItem.menu = buildMenu()
    }

    private func disabledItem(_ title: String) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: nil, keyEquivalent: "")
        item.isEnabled = false
        return item
    }

    private func makeAction(_ title: String, _ sel: Selector) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: sel, keyEquivalent: "")
        item.target = self
        return item
    }

    private func buildMenu() -> NSMenu {
        let menu = NSMenu()
        menu.autoenablesItems = false

        menu.addItem(makeAction("Open ChargeWise Dashboard", #selector(showDashboard)))
        menu.addItem(NSMenuItem.separator())

        guard let s = store.status else {
            menu.addItem(disabledItem("Starting offline daemon…"))
            menu.addItem(NSMenuItem.separator())
            menu.addItem(makeAction("Quit Menu Bar", #selector(quitApp)))
            return menu
        }

        if (s.is_ringing ?? false) || s.active_alarm != nil {
            if let active = s.active_alarm {
                menu.addItem(disabledItem("🔔 \(active.title)"))
            }
            menu.addItem(makeAction("Stop & Dismiss Alarm", #selector(dismissAlarm)))
            menu.addItem(makeAction("Snooze 5 Minutes", #selector(snooze5)))
            menu.addItem(makeAction("Snooze 10 Minutes", #selector(snooze10)))
            menu.addItem(NSMenuItem.separator())
        }

        let pct = Int((s.battery_percentage ?? 0).rounded())
        let stateStr = (s.is_charging ?? false) ? "Charging" : ((s.power_plugged ?? false) ? "AC Connected" : "On Battery")
        menu.addItem(disabledItem("\(s.device_name ?? "Mac") · \(pct)% · \(stateStr)"))
        if let health = s.battery_health_pct, let cyc = s.cycle_count {
            menu.addItem(disabledItem("Health \(Int(health.rounded()))% (\(s.battery_condition ?? "Normal")) · \(cyc) cycles"))
        }

        menu.addItem(NSMenuItem.separator())

        let targetMenu = NSMenu()
        let curTarget = s.target_percentage ?? 80
        for t in [70, 75, 80, 85, 90, 95, 100] {
            let mi = NSMenuItem(title: "\(t)%", action: #selector(selectTarget(_:)), keyEquivalent: "")
            mi.target = self
            mi.tag = t
            if t == curTarget { mi.state = .on }
            targetMenu.addItem(mi)
        }
        let targetRoot = NSMenuItem(title: "Target Alert: \(curTarget)%", action: nil, keyEquivalent: "")
        targetRoot.submenu = targetMenu
        menu.addItem(targetRoot)

        let enabled = s.alarm_enabled ?? true
        menu.addItem(makeAction(enabled ? "Mute Sound Alarms" : "Unmute Sound Alarms", #selector(toggleMute)))
        menu.addItem(makeAction("Test Ringtone", #selector(testAlarm)))
        menu.addItem(makeAction("Read Hardware Now", #selector(pollNow)))

        menu.addItem(NSMenuItem.separator())
        menu.addItem(makeAction("Open Web Analytics (Optional)", #selector(openWebDashboard)))
        menu.addItem(makeAction("Quit Menu Bar (Monitor Stays On)", #selector(quitApp)))
        return menu
    }

    @objc private func selectTarget(_ sender: NSMenuItem) {
        store.sendCommand(["action": "set_target", "target_percentage": sender.tag])
    }
    @objc private func dismissAlarm() { store.sendCommand(["action": "dismiss_alarm"]) }
    @objc private func snooze5() { store.sendCommand(["action": "snooze", "minutes": 5]) }
    @objc private func snooze10() { store.sendCommand(["action": "snooze", "minutes": 10]) }
    @objc private func toggleMute() { store.sendCommand(["action": "toggle_mute"]) }
    @objc private func testAlarm() { store.sendCommand(["action": "test_alarm"]) }
    @objc private func pollNow() { store.sendCommand(["action": "poll_now"]) }

    @objc private func openWebDashboard() {
        if let url = URL(string: "http://localhost:5173/dashboard") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func quitApp() {
        NSApp.terminate(nil)
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.run()
