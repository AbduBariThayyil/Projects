import SwiftUI
import UniformTypeIdentifiers

class BridgeObserver: NSObject, ObservableObject, EmulatorBridgeDelegate {
    @Published var isConnected: Bool = false
    @Published var isHosting: Bool = false
    @Published var peerName: String = "Offline"
    @Published var isTurbo: Bool = false
    @Published var turboMultiplier: UInt8 = 3
    @Published var isRewinding: Bool = false
    @Published var rewindFill: Double = 0.0
    private var rewindTimer: Timer?

    override init() {
        super.init()
        EmulatorBridge.shared.delegate = self
        rewindTimer = Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            let rew = EmulatorBridge.shared.isRewinding
            if self.isRewinding != rew { self.isRewinding = rew }
            if rew { self.rewindFill = Double(EmulatorBridge.shared.rewindFillProgress) }
        }
    }

    deinit {
        rewindTimer?.invalidate()
    }

    func emulatorDidUpdateTurboState(_ isTurbo: Bool, multiplier: UInt8) {
        self.isTurbo = isTurbo
        self.turboMultiplier = multiplier
    }

    func emulatorDidConnectPeer(_ peerIP: String) {
        self.isConnected = true
        self.isHosting = false
        self.peerName = peerIP
    }

    func emulatorDidDisconnect() {
        self.isConnected = false
        self.isHosting = false
        self.peerName = "Offline"
    }
}

struct ContentView: View {
    @StateObject private var discovery = BonjourDiscovery()
    @StateObject private var controllerManager = GameControllerManager()
    @StateObject private var bridgeObserver = BridgeObserver()
    @StateObject private var gamepadLayout = GamepadLayoutSettings()

    @AppStorage("cfg_rewind_min") private var rewindMinutes: Int = 10
    @AppStorage("cfg_rewind_step") private var rewindStepFrames: Int = 10
    @AppStorage("cfg_autosave_sec") private var autoSaveSec: Int = 5

    @State private var keysBitmask: UInt32 = 0
    @State private var isShowingLobby: Bool = false
    @State private var isShowingLibrary: Bool = false
    @State private var isShowingSettings: Bool = false
    @State private var isEditingLayout: Bool = false
    @State private var isImportingROM: Bool = false
    @State private var manualIP: String = ""
    @State private var loadedROMName: String = "No ROM Loaded"
    @State private var romFiles: [URL] = []
    @State private var statusBanner: String? = nil

    var body: some View {
        GeometryReader { geo in
            let isLandscape = geo.size.width > geo.size.height
            ZStack {
                Color(red: 0.07, green: 0.07, blue: 0.09).ignoresSafeArea()

                VStack(spacing: 8) {
                    topBar

                    if isLandscape {
                        HStack(spacing: 12) {
                            MetalView()
                                .aspectRatio(1.5, contentMode: .fit)
                                .frame(maxWidth: geo.size.width * 0.65, maxHeight: geo.size.height * 0.65)
                                .background(Color.black)
                                .cornerRadius(12)
                        }
                        VirtualGamepad(keysBitmask: $keysBitmask, layout: gamepadLayout, isEditingLayout: $isEditingLayout)
                            .frame(maxHeight: geo.size.height * 0.30)
                    } else {
                        MetalView()
                            .aspectRatio(1.5, contentMode: .fit)
                            .frame(maxWidth: .infinity, maxHeight: geo.size.height * 0.45)
                            .background(Color.black)
                            .cornerRadius(12)
                            .padding(.horizontal, 12)

                        Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                        VirtualGamepad(keysBitmask: $keysBitmask, layout: gamepadLayout, isEditingLayout: $isEditingLayout)
                            .padding(.bottom, 8)
                    }
                }

                if isEditingLayout {
                    VStack {
                        HStack {
                            Text("Drag any button to remap its position")
                                .font(.caption.bold())
                                .foregroundColor(.black)
                            Button("Done") { isEditingLayout = false }
                                .font(.caption.bold())
                                .padding(.horizontal, 10)
                                .padding(.vertical, 4)
                                .background(Color.black)
                                .foregroundColor(.yellow)
                                .cornerRadius(8)
                        }
                        .padding(10)
                        .background(Color.yellow)
                        .cornerRadius(12)
                        .padding(.top, 50)
                        Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                    }
                }

                if let banner = statusBanner {
                    VStack {
                        Text(banner)
                            .font(.caption.bold())
                            .foregroundColor(.black)
                            .padding(.horizontal, 14)
                            .padding(.vertical, 6)
                            .background(Color.green.opacity(0.9))
                            .cornerRadius(10)
                            .padding(.top, 46)
                        Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                    }
                }
            }
        }
        .onChange(of: keysBitmask) { newValue in
            EmulatorBridge.shared.setKeys(newValue)
        }
        .sheet(isPresented: $isShowingLobby) {
            lobbySheet
        }
        .sheet(isPresented: $isShowingLibrary) {
            librarySheet
        }
        .sheet(isPresented: $isShowingSettings) {
            settingsSheet
        }
        .fileImporter(isPresented: $isImportingROM,
                      allowedContentTypes: [UTType.data],
                      allowsMultipleSelection: false) { result in
            if case let .success(urls) = result, let srcURL = urls.first {
                importAndLoadROM(from: srcURL)
            }
        }
        .onAppear {
            discovery.startScanning()
            EmulatorBridge.shared.configureRewindMinutes(Int32(rewindMinutes), intervalFrames: Int32(rewindStepFrames))
            EmulatorBridge.shared.setAutoSaveIntervalSec(Int32(autoSaveSec))
            refreshROMFiles()
            if let firstROM = romFiles.first {
                loadROM(url: firstROM)
            }
        }
    }

    private var topBar: some View {
        HStack(spacing: 10) {
            Button(action: {
                refreshROMFiles()
                isShowingLibrary = true
            }) {
                HStack(spacing: 6) {
                    Image(systemName: "folder.fill")
                    Text(loadedROMName)
                        .lineLimit(1)
                }
                .font(.caption.bold())
                .foregroundColor(.white)
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Color.white.opacity(0.12))
                .cornerRadius(12)
            }

            Button(action: { isShowingLobby = true }) {
                HStack(spacing: 6) {
                    Circle()
                        .fill(bridgeObserver.isConnected ? Color.green : (bridgeObserver.isHosting ? Color.orange : Color.yellow))
                        .frame(width: 8, height: 8)
                    Text(bridgeObserver.isConnected ? "Linked: \(bridgeObserver.peerName)" : (bridgeObserver.isHosting ? "Hosting..." : "Link Remote"))
                        .font(.caption.bold())
                        .foregroundColor(.white)
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Color.white.opacity(0.12))
                .cornerRadius(12)
            }

            Menu {
                if EmulatorBridge.shared.isHostOrSinglePlayer {
                    Button("Save slot 1") {
                        let ok = EmulatorBridge.shared.saveStateSlot(1)
                        showToast(ok ? "Save slot 1" : "Save Failed")
                    }
                    Button("Load slot 1") {
                        let ok = EmulatorBridge.shared.loadStateSlot(1)
                        showToast(ok ? "Load slot 1" : "Slot 1 Empty")
                    }
                    Divider()
                    Button("0.25x (Slow)") { setSpeed(25, active: true) }
                    Button("0.5x (Slow)")  { setSpeed(50, active: true) }
                    Button("0.75x (Slow)") { setSpeed(75, active: true) }
                    Button("1x (Normal)")  { setSpeed(2, active: false) }
                    Button("2x Fast")      { setSpeed(2, active: true) }
                    Button("3x Fast")      { setSpeed(3, active: true) }
                    Button("4x Fast")      { setSpeed(4, active: true) }
                    Button("8x Fast")      { setSpeed(8, active: true) }
                    Button("MAX (Unbounded)") { setSpeed(255, active: true) }
                } else {
                    Text("Client Mode: Host controls Save/Load/FF")
                }
            } label: {
                Image(systemName: "ellipsis.circle.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()

            if bridgeObserver.isRewinding {
                HStack(spacing: 6) {
                    Text("<< REW")
                        .font(.caption2.bold())
                        .foregroundColor(.black)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 3)
                        .background(Color.purple)
                        .cornerRadius(6)
                    ProgressView(value: bridgeObserver.rewindFill)
                        .tint(.purple)
                        .frame(width: 60)
                }
            } else if bridgeObserver.isTurbo {
                Text(speedLabel(bridgeObserver.turboMultiplier))
                    .font(.caption2.bold())
                    .foregroundColor(.black)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(bridgeObserver.turboMultiplier == 255 ? Color.pink : (bridgeObserver.turboMultiplier >= 25 && bridgeObserver.turboMultiplier <= 75 ? Color.cyan : Color.orange))
                    .cornerRadius(8)
            }

            if controllerManager.isControllerConnected {
                Image(systemName: "gamecontroller.fill")
                    .foregroundColor(.green)
                    .font(.subheadline)
            }
        }
        .padding(.horizontal, 16)
        .padding(.top, 6)
    }

    private var librarySheet: some View {
        NavigationView {
            List {
                Section(header: Text("GBA Games (Documents)")) {
                    if romFiles.isEmpty {
                        Text("No .gba ROMs imported yet. Tap 'Import .gba ROM' below or drop files into GBA Crossplay in the Files app.")
                            .foregroundColor(.secondary)
                            .font(.subheadline)
                    } else {
                        ForEach(romFiles, id: \.self) { url in
                            Button(action: {
                                loadROM(url: url)
                                isShowingLibrary = false
                            }) {
                                HStack {
                                    Image(systemName: "gamecontroller")
                                    Text(url.deletingPathExtension().lastPathComponent)
                                        .foregroundColor(.primary)
                                    Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                                    if url.deletingPathExtension().lastPathComponent == loadedROMName {
                                        Image(systemName: "checkmark.circle.fill")
                                            .foregroundColor(.green)
                                    }
                                }
                            }
                        }
                    }
                }

                Section {
                    Button(action: { isImportingROM = true }) {
                        Label("Import .gba ROM from Files", systemImage: "plus.circle.fill")
                    }
                }
            }
            .navigationTitle("ROM Library")
            .navigationBarItems(trailing: Button("Done") { isShowingLibrary = false })
        }
    }

    private var lobbySheet: some View {
        NavigationView {
            List {
                Section(header: Text("Link Status (My Boy! Mode)")) {
                    if bridgeObserver.isConnected || bridgeObserver.isHosting {
                        HStack {
                            Text(bridgeObserver.isConnected ? "Connected to \(bridgeObserver.peerName)" : "Hosting on port 52841 (waiting for peer...)")
                                .font(.subheadline)
                            Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                            Button("Disconnect", role: .destructive) {
                                EmulatorBridge.shared.disconnect()
                                bridgeObserver.isHosting = false
                                bridgeObserver.isConnected = false
                            }
                        }
                    } else {
                        Button(action: {
                            if EmulatorBridge.shared.startHosting(onPort: 52841) {
                                bridgeObserver.isHosting = true
                                showToast("Hosting on Port 52841")
                                isShowingLobby = false
                            }
                        }) {
                            Label("Host Link Server (Wi-Fi)", systemImage: "antenna.radiowaves.left.and.right")
                        }
                    }
                }

                Section(header: Text("Nearby Hosts (Auto-Discovery)")) {
                    if discovery.hosts.isEmpty {
                        HStack {
                            ProgressView()
                                .padding(.trailing, 8)
                            Text("Searching Wi-Fi for GBA Hosts...")
                                .foregroundColor(.secondary)
                        }
                    } else {
                        ForEach(discovery.hosts) { host in
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(host.name)
                                        .font(.headline)
                                    Text("\(host.gameTitle) • \(host.ip):\(host.port)")
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                }
                                Button(action: { isShowingSettings = true }) {
                Image(systemName: "gearshape.fill")
                    .font(.title3)
                    .foregroundColor(.white.opacity(0.85))
            }

            Spacer()
                                Button("Join") {
                                    connect(to: host.ip, port: host.port)
                                }
                                .buttonStyle(.borderedProminent)
                            }
                        }
                    }
                }

                Section(header: Text("Manual Connect")) {
                    HStack {
                        TextField("Host IP (e.g. 192.168.1.15)", text: $manualIP)
                            .keyboardType(.numbersAndPunctuation)
                        Button("Connect") {
                            connect(to: manualIP, port: 52841)
                        }
                        .disabled(manualIP.isEmpty)
                    }
                }
            }
            .navigationTitle("Link Remote")
            .navigationBarItems(trailing: Button("Done") { isShowingLobby = false })
        }
    }

    private var settingsSheet: some View {
        NavigationView {
            Form {
                Section(header: Text("Rewind (Single Player)")) {
                    Picker("Rewind Buffer", selection: $rewindMinutes) {
                        Text("Off").tag(0)
                        Text("2 Minutes").tag(2)
                        Text("5 Minutes").tag(5)
                        Text("10 Minutes").tag(10)
                        Text("15 Minutes").tag(15)
                    }
                    .onChange(of: rewindMinutes) { val in
                        EmulatorBridge.shared.configureRewindMinutes(Int32(val), intervalFrames: Int32(rewindStepFrames))
                    }

                    Picker("Snapshot Precision", selection: $rewindStepFrames) {
                        Text("Every 5 frames (Ultra)").tag(5)
                        Text("Every 10 frames (Default)").tag(10)
                        Text("Every 15 frames").tag(15)
                        Text("Every 30 frames (Light)").tag(30)
                    }
                    .onChange(of: rewindStepFrames) { val in
                        EmulatorBridge.shared.configureRewindMinutes(Int32(rewindMinutes), intervalFrames: Int32(val))
                    }
                }

                Section(header: Text("Save File Sync (.sav)")) {
                    Picker("Auto-Save Frequency", selection: $autoSaveSec) {
                        Text("Every 5 seconds").tag(5)
                        Text("Every 10 seconds").tag(10)
                        Text("Every 30 seconds").tag(30)
                        Text("Every 60 seconds").tag(60)
                        Text("On Exit Only").tag(0)
                    }
                    .onChange(of: autoSaveSec) { val in
                        EmulatorBridge.shared.setAutoSaveIntervalSec(Int32(val))
                    }

                    Button("Flush Save to Disk Now") {
                        EmulatorBridge.shared.flushSave()
                        showToast("Save Flushed")
                    }
                }

                Section(header: Text("On-Screen Buttons (Add / Remove)")) {
                    Toggle("Rewind Button (REW)", isOn: $gamepadLayout.showRewind)
                    Toggle("Spam Button (SPAM)", isOn: $gamepadLayout.showSpam)
                    Toggle("Turbo Button", isOn: $gamepadLayout.showTurbo)
                    Toggle("L Shoulder", isOn: $gamepadLayout.showL)
                    Toggle("R Shoulder", isOn: $gamepadLayout.showR)
                    Toggle("Start Button", isOn: $gamepadLayout.showStart)
                    Toggle("Select Button", isOn: $gamepadLayout.showSelect)
                }

                Section(header: Text("Remap Button Positions")) {
                    Button(isEditingLayout ? "Finish Moving Buttons" : "Move / Remap Buttons on Screen") {
                        isEditingLayout.toggle()
                        isShowingSettings = false
                    }
                    Button("Reset Button Positions", role: .destructive) {
                        gamepadLayout.resetPositions()
                    }
                }
            }
            .navigationTitle("Settings")
            .navigationBarItems(trailing: Button("Done") { isShowingSettings = false })
        }
    }

    private func connect(to ip: String, port: UInt16) {
        if EmulatorBridge.shared.connect(toHost: ip, port: port) {
            isShowingLobby = false
            showToast("Linked with \(ip)")
        } else {
            showToast("Connection failed")
        }
    }

    private func documentsDir() -> URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }

    private func refreshROMFiles() {
        let dir = documentsDir()
        let items = (try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)) ?? []
        romFiles = items.filter { $0.pathExtension.lowercased() == "gba" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    private func importAndLoadROM(from srcURL: URL) {
        let accessed = srcURL.startAccessingSecurityScopedResource()
        defer { if accessed { srcURL.stopAccessingSecurityScopedResource() } }

        let dstURL = documentsDir().appendingPathComponent(srcURL.lastPathComponent)
        do {
            if FileManager.default.fileExists(atPath: dstURL.path) {
                try FileManager.default.removeItem(at: dstURL)
            }
            try FileManager.default.copyItem(at: srcURL, to: dstURL)
            refreshROMFiles()
            loadROM(url: dstURL)
            isShowingLibrary = false
        } catch {
            showToast("Import failed")
        }
    }

    private func loadROM(url: URL) {
        if EmulatorBridge.shared.loadROM(atPath: url.path) {
            loadedROMName = EmulatorBridge.shared.gameTitle
            EmulatorBridge.shared.startEmulation()
        } else {
            showToast("Failed to load ROM")
        }
    }

    private func setSpeed(_ mult: UInt8, active: Bool) {
        EmulatorBridge.shared.setTurboMultiplier(mult)
        EmulatorBridge.shared.setTurboActive(active)
    }

    private func speedLabel(_ mult: UInt8) -> String {
        switch mult {
        case 255: return "MAX"
        case 25:  return "0.25x"
        case 50:  return "0.5x"
        case 75:  return "0.75x"
        default:  return "\(mult)x"
        }
    }

    private func showToast(_ msg: String) {
        statusBanner = msg
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.2) {
            if statusBanner == msg { statusBanner = nil }
        }
    }
}
