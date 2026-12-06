import SwiftUI

class GamepadLayoutSettings: ObservableObject {
    @AppStorage("btn_show_l") var showL: Bool = true
    @AppStorage("btn_show_r") var showR: Bool = true
    @AppStorage("btn_show_start") var showStart: Bool = true
    @AppStorage("btn_show_select") var showSelect: Bool = true
    @AppStorage("btn_show_turbo") var showTurbo: Bool = true
    @AppStorage("btn_show_rewind") var showRewind: Bool = true
    @AppStorage("btn_show_spam") var showSpam: Bool = true
    @AppStorage("btn_show_qs") var showQuickSave: Bool = false
    @AppStorage("btn_show_ql") var showQuickLoad: Bool = false

    @AppStorage("pos_dpad_x") var dpadX: Double = 0
    @AppStorage("pos_dpad_y") var dpadY: Double = 0
    @AppStorage("pos_ab_x") var abX: Double = 0
    @AppStorage("pos_ab_y") var abY: Double = 0
    @AppStorage("pos_l_x") var lX: Double = 0
    @AppStorage("pos_l_y") var lY: Double = 0
    @AppStorage("pos_r_x") var rX: Double = 0
    @AppStorage("pos_r_y") var rY: Double = 0
    @AppStorage("pos_turbo_x") var turboX: Double = 0
    @AppStorage("pos_turbo_y") var turboY: Double = 0
    @AppStorage("pos_rewind_x") var rewindX: Double = 0
    @AppStorage("pos_rewind_y") var rewindY: Double = 0
    @AppStorage("pos_spam_x") var spamX: Double = 0
    @AppStorage("pos_spam_y") var spamY: Double = 0
    @AppStorage("pos_qs_x") var qsX: Double = 0
    @AppStorage("pos_qs_y") var qsY: Double = 0
    @AppStorage("pos_ql_x") var qlX: Double = 0
    @AppStorage("pos_ql_y") var qlY: Double = 0
    @AppStorage("pos_menu_x") var menuX: Double = 0
    @AppStorage("pos_menu_y") var menuY: Double = 0

    struct Snapshot {
        let showL, showR, showStart, showSelect, showTurbo, showRewind, showSpam, showQuickSave, showQuickLoad: Bool
        let dpadX, dpadY, abX, abY, lX, lY, rX, rY, turboX, turboY, rewindX, rewindY, spamX, spamY, qsX, qsY, qlX, qlY, menuX, menuY: Double
    }

    func captureSnapshot() -> Snapshot {
        Snapshot(
            showL: showL, showR: showR, showStart: showStart, showSelect: showSelect,
            showTurbo: showTurbo, showRewind: showRewind, showSpam: showSpam,
            showQuickSave: showQuickSave, showQuickLoad: showQuickLoad,
            dpadX: dpadX, dpadY: dpadY, abX: abX, abY: abY, lX: lX, lY: lY, rX: rX, rY: rY,
            turboX: turboX, turboY: turboY, rewindX: rewindX, rewindY: rewindY,
            spamX: spamX, spamY: spamY, qsX: qsX, qsY: qsY, qlX: qlX, qlY: qlY,
            menuX: menuX, menuY: menuY
        )
    }

    func restoreSnapshot(_ s: Snapshot) {
        showL = s.showL; showR = s.showR; showStart = s.showStart; showSelect = s.showSelect
        showTurbo = s.showTurbo; showRewind = s.showRewind; showSpam = s.showSpam
        showQuickSave = s.showQuickSave; showQuickLoad = s.showQuickLoad
        dpadX = s.dpadX; dpadY = s.dpadY; abX = s.abX; abY = s.abY
        lX = s.lX; lY = s.lY; rX = s.rX; rY = s.rY
        turboX = s.turboX; turboY = s.turboY; rewindX = s.rewindX; rewindY = s.rewindY
        spamX = s.spamX; spamY = s.spamY; qsX = s.qsX; qsY = s.qsY; qlX = s.qlX; qlY = s.qlY
        menuX = s.menuX; menuY = s.menuY
    }

    func resetPositions() {
        dpadX = 0; dpadY = 0
        abX = 0; abY = 0
        lX = 0; lY = 0
        rX = 0; rY = 0
        turboX = 0; turboY = 0
        rewindX = 0; rewindY = 0
        spamX = 0; spamY = 0
        qsX = 0; qsY = 0
        qlX = 0; qlY = 0
        menuX = 0; menuY = 0
    }

    func resetToDefaults() {
        resetPositions()
        showL = true
        showR = true
        showStart = true
        showSelect = true
        showTurbo = true
        showRewind = true
        showSpam = true
        showQuickSave = false
        showQuickLoad = false
    }
}

private struct DraggableControl<Content: View>: View {
    @Binding var x: Double
    @Binding var y: Double
    let isEditingLayout: Bool
    @ViewBuilder let content: () -> Content
    @State private var dragStart: CGSize? = nil

    var body: some View {
        content()
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(Color.yellow, style: StrokeStyle(lineWidth: isEditingLayout ? 2 : 0, dash: [5]))
            )
            .offset(x: x, y: y)
            .highPriorityGesture(
                isEditingLayout ? DragGesture(minimumDistance: 0)
                    .onChanged { val in
                        if dragStart == nil {
                            dragStart = CGSize(width: x, height: y)
                        }
                        if let start = dragStart {
                            x = start.width + val.translation.width
                            y = start.height + val.translation.height
                        }
                    }
                    .onEnded { _ in
                        dragStart = nil
                    } : nil
            )
    }
}

struct VirtualGamepad: View {
    @ObservedObject var layout: GamepadLayoutSettings
    @Binding var isEditingLayout: Bool
    var onToast: ((String) -> Void)? = nil

    @State private var keysBitmask: UInt32 = 0
    @State private var isTurboActive: Bool = false
    @State private var isRewindActive: Bool = false
    @State private var isPickingSpam: Bool = false
    @State private var spamMask: UInt32 = 0
    private let haptic = UIImpactFeedbackGenerator(style: .light)

    var body: some View {
        VStack {
            // Top Utility & Shoulder Row
            HStack(spacing: 12) {
                if layout.showL {
                    draggableControl(x: $layout.lX, y: $layout.lY) {
                        shoulderButton("L", bit: 9)
                    }
                }

                Spacer()

                if layout.showRewind {
                    draggableControl(x: $layout.rewindX, y: $layout.rewindY) {
                        rewindPill
                    }
                }

                if layout.showSpam {
                    draggableControl(x: $layout.spamX, y: $layout.spamY) {
                        spamPill
                    }
                }

                if layout.showTurbo {
                    draggableControl(x: $layout.turboX, y: $layout.turboY) {
                        turboPill
                    }
                }

                if layout.showQuickSave {
                    draggableControl(x: $layout.qsX, y: $layout.qsY) {
                        quickSavePill
                    }
                }

                if layout.showQuickLoad {
                    draggableControl(x: $layout.qlX, y: $layout.qlY) {
                        quickLoadPill
                    }
                }

                Spacer()

                if layout.showR {
                    draggableControl(x: $layout.rX, y: $layout.rY) {
                        shoulderButton("R", bit: 8)
                    }
                }
            }
            .padding(.horizontal, 24)

            Spacer()

            // Main Controls: D-Pad, Start/Select, and A/B
            HStack(alignment: .bottom) {
                draggableControl(x: $layout.dpadX, y: $layout.dpadY) {
                    dpadView
                }

                Spacer()

                if layout.showSelect || layout.showStart {
                    draggableControl(x: $layout.menuX, y: $layout.menuY) {
                        HStack(spacing: 16) {
                            if layout.showSelect { menuPill(name: "SELECT", bit: 2) }
                            if layout.showStart  { menuPill(name: "START", bit: 3) }
                        }
                        .padding(.bottom, 20)
                    }
                }

                Spacer()

                draggableControl(x: $layout.abX, y: $layout.abY) {
                    abView
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 16)
        }
    }

    @ViewBuilder
    private func draggableControl<Content: View>(x: Binding<Double>, y: Binding<Double>, @ViewBuilder content: @escaping () -> Content) -> some View {
        DraggableControl(x: x, y: y, isEditingLayout: isEditingLayout, content: content)
    }

    private func shoulderButton(_ title: String, bit: Int) -> some View {
        let isSpamming = (spamMask & (1 << bit)) != 0
        return Text(title)
            .font(.headline)
            .foregroundColor(.white)
            .frame(width: 80, height: 44)
            .background(Color.white.opacity(0.15))
            .cornerRadius(12)
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(isSpamming ? Color.cyan : Color.clear, lineWidth: 2))
            .simultaneousGesture(
                isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                    .onChanged { _ in setKey(bit, down: true) }
                    .onEnded { _ in setKey(bit, down: false) }
            )
    }

    private var spamPill: some View {
        Button(action: {
            if !isEditingLayout {
                haptic.impactOccurred()
                isPickingSpam.toggle()
            }
        }) {
            HStack(spacing: 4) {
                Image(systemName: "repeat")
                Text(isPickingSpam ? "PICK" : "SPAM")
            }
            .font(.caption.bold())
            .foregroundColor(isPickingSpam ? .black : .white)
            .frame(width: 84, height: 38)
            .background(isPickingSpam ? Color.yellow : (spamMask != 0 ? Color.cyan.opacity(0.55) : Color.cyan.opacity(0.25)))
            .cornerRadius(19)
            .overlay(
                RoundedRectangle(cornerRadius: 19)
                    .stroke(isPickingSpam ? Color.yellow : Color.cyan, lineWidth: (isPickingSpam || spamMask != 0) ? 2 : 1)
            )
        }
    }

    private var rewindPill: some View {
        HStack(spacing: 4) {
            Image(systemName: "backward.fill")
            Text("REW")
        }
        .font(.caption.bold())
        .foregroundColor(isRewindActive ? .black : .white)
        .frame(width: 84, height: 38)
        .background(isRewindActive ? Color.purple : Color.purple.opacity(0.35))
        .cornerRadius(19)
        .overlay(
            RoundedRectangle(cornerRadius: 19)
                .stroke(Color.purple, lineWidth: isRewindActive ? 2 : 1)
        )
        .simultaneousGesture(
            isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                .onChanged { _ in
                    if !isRewindActive {
                        isRewindActive = true
                        haptic.impactOccurred()
                        EmulatorBridge.shared.setRewindActive(true)
                    }
                }
                .onEnded { _ in
                    isRewindActive = false
                    EmulatorBridge.shared.setRewindActive(false)
                }
        )
    }

    private var quickSavePill: some View {
        Button(action: {
            if !isEditingLayout {
                haptic.impactOccurred()
                let ok = EmulatorBridge.shared.saveStateSlot(1)
                onToast?(ok ? "Save slot 1" : "Save Failed")
            }
        }) {
            HStack(spacing: 4) {
                Image(systemName: "square.and.arrow.down")
                Text("QS")
            }
            .font(.caption.bold())
            .foregroundColor(.white)
            .frame(width: 68, height: 38)
            .background(Color.green.opacity(0.32))
            .cornerRadius(19)
            .overlay(RoundedRectangle(cornerRadius: 19).stroke(Color.green, lineWidth: 1))
        }
    }

    private var quickLoadPill: some View {
        Button(action: {
            if !isEditingLayout {
                haptic.impactOccurred()
                let ok = EmulatorBridge.shared.loadStateSlot(1)
                onToast?(ok ? "Load slot 1" : "Slot 1 Empty")
            }
        }) {
            HStack(spacing: 4) {
                Image(systemName: "arrow.uturn.down.circle")
                Text("QL")
            }
            .font(.caption.bold())
            .foregroundColor(.white)
            .frame(width: 68, height: 38)
            .background(Color.teal.opacity(0.32))
            .cornerRadius(19)
            .overlay(RoundedRectangle(cornerRadius: 19).stroke(Color.teal, lineWidth: 1))
        }
    }

    private var turboPill: some View {
        Button(action: {
            if !isEditingLayout {
                isTurboActive.toggle()
                haptic.impactOccurred()
                EmulatorBridge.shared.setTurboActive(isTurboActive)
            }
        }) {
            HStack(spacing: 4) {
                Image(systemName: "bolt.fill")
                Text("TURBO")
            }
            .font(.caption.bold())
            .foregroundColor(isTurboActive ? .black : .white)
            .frame(width: 90, height: 38)
            .background(isTurboActive ? Color.orange : Color.orange.opacity(0.3))
            .cornerRadius(19)
            .overlay(
                RoundedRectangle(cornerRadius: 19)
                    .stroke(Color.orange, lineWidth: isTurboActive ? 2 : 1)
            )
        }
    }

    private var dpadView: some View {
        let upOn    = (keysBitmask & (1 << 6)) != 0
        let downOn  = (keysBitmask & (1 << 7)) != 0
        let leftOn  = (keysBitmask & (1 << 5)) != 0
        let rightOn = (keysBitmask & (1 << 4)) != 0

        return ZStack {
            Circle()
                .fill(Color.white.opacity(0.08))
                .frame(width: 150, height: 150)

            dpadArrow(icon: "arrowtriangle.up.fill", pressed: upOn, bit: 6).offset(y: -44)
            dpadArrow(icon: "arrowtriangle.down.fill", pressed: downOn, bit: 7).offset(y: 44)
            dpadArrow(icon: "arrowtriangle.left.fill", pressed: leftOn, bit: 5).offset(x: -44)
            dpadArrow(icon: "arrowtriangle.right.fill", pressed: rightOn, bit: 4).offset(x: 44)
        }
        .contentShape(Circle())
        .gesture(
            isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                .onChanged { value in
                    let dx = value.location.x - 75.0
                    let dy = value.location.y - 75.0
                    let dist = hypot(dx, dy)
                    let dpadMask: UInt32 = (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7)
                    if isPickingSpam {
                        if dist > 14.0 {
                            let bit: Int = abs(dx) > abs(dy) ? (dx > 0 ? 4 : 5) : (dy > 0 ? 7 : 6)
                            haptic.impactOccurred()
                            spamMask ^= (1 << bit)
                            EmulatorBridge.shared.setSpamKeys(spamMask)
                            isPickingSpam = false
                        }
                        return
                    }
                    var next = keysBitmask & ~dpadMask
                    if dist > 14.0 {
                        let bit: Int = abs(dx) > abs(dy) ? (dx > 0 ? 4 : 5) : (dy > 0 ? 7 : 6)
                        if (keysBitmask & (1 << bit)) == 0 {
                            haptic.impactOccurred()
                            haptic.prepare()
                        }
                        next |= (1 << bit)
                    }
                    if next != keysBitmask {
                        keysBitmask = next
                        EmulatorBridge.shared.setKeys(next)
                    }
                }
                .onEnded { _ in
                    let dpadMask: UInt32 = (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7)
                    let next = keysBitmask & ~dpadMask
                    if next != keysBitmask {
                        keysBitmask = next
                        EmulatorBridge.shared.setKeys(next)
                    }
                }
        )
    }

    @ViewBuilder
    private func dpadArrow(icon: String, pressed: Bool, bit: Int) -> some View {
        let isSpamming = (spamMask & (1 << bit)) != 0
        Image(systemName: icon)
            .font(.title2)
            .foregroundColor(pressed ? .white : .white.opacity(0.5))
            .frame(width: 48, height: 48)
            .background(pressed ? Color.white.opacity(0.25) : Color.clear)
            .clipShape(Circle())
            .overlay(Circle().stroke(isSpamming ? Color.cyan : Color.clear, lineWidth: 2))
    }

    private var abView: some View {
        ZStack {
            actionButton(name: "B", bit: 1, color: .red).offset(x: -36, y: 20)
            actionButton(name: "A", bit: 0, color: .blue).offset(x: 36, y: -20)
        }
        .frame(width: 140, height: 140)
    }

    @ViewBuilder
    private func dpadDirection(icon: String, bit: Int) -> some View {
        let isPressed = (keysBitmask & (1 << bit)) != 0
        let isSpamming = (spamMask & (1 << bit)) != 0
        Image(systemName: icon)
            .font(.title2)
            .foregroundColor(isPressed ? .white : .white.opacity(0.5))
            .frame(width: 48, height: 48)
            .background(isPressed ? Color.white.opacity(0.25) : Color.clear)
            .clipShape(Circle())
            .overlay(Circle().stroke(isSpamming ? Color.cyan : Color.clear, lineWidth: 2))
            .simultaneousGesture(
                isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                    .onChanged { _ in setKey(bit, down: true) }
                    .onEnded { _ in setKey(bit, down: false) }
            )
    }

    @ViewBuilder
    private func actionButton(name: String, bit: Int, color: Color) -> some View {
        let isPressed = (keysBitmask & (1 << bit)) != 0
        let isSpamming = (spamMask & (1 << bit)) != 0
        Text(name)
            .font(.title2.bold())
            .foregroundColor(.white)
            .frame(width: 64, height: 64)
            .background(isPressed ? color.opacity(0.85) : color.opacity(0.45))
            .clipShape(Circle())
            .overlay(Circle().stroke(isSpamming ? Color.cyan : Color.white.opacity(0.3), lineWidth: isSpamming ? 3 : 1.5))
            .scaleEffect(isPressed ? 0.92 : 1.0)
            .simultaneousGesture(
                isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                    .onChanged { _ in setKey(bit, down: true) }
                    .onEnded { _ in setKey(bit, down: false) }
            )
    }

    @ViewBuilder
    private func menuPill(name: String, bit: Int) -> some View {
        let isPressed = (keysBitmask & (1 << bit)) != 0
        let isSpamming = (spamMask & (1 << bit)) != 0
        Text(name)
            .font(.system(size: 10, weight: .bold))
            .foregroundColor(.white.opacity(0.8))
            .frame(width: 58, height: 26)
            .background(isPressed ? Color.white.opacity(0.4) : Color.white.opacity(0.15))
            .cornerRadius(13)
            .overlay(RoundedRectangle(cornerRadius: 13).stroke(isSpamming ? Color.cyan : Color.clear, lineWidth: 2))
            .simultaneousGesture(
                isEditingLayout ? nil : DragGesture(minimumDistance: 0)
                    .onChanged { _ in setKey(bit, down: true) }
                    .onEnded { _ in setKey(bit, down: false) }
            )
    }

    private func setKey(_ bit: Int, down: Bool) {
        if isPickingSpam {
            if down {
                haptic.impactOccurred()
                spamMask ^= (1 << bit)
                EmulatorBridge.shared.setSpamKeys(spamMask)
                isPickingSpam = false
            }
            return
        }
        let wasPressed = (keysBitmask & (1 << bit)) != 0
        if down && !wasPressed {
            haptic.impactOccurred()
            haptic.prepare()
            let next = keysBitmask | (1 << bit)
            keysBitmask = next
            EmulatorBridge.shared.setKeys(next)
        } else if !down && wasPressed {
            let next = keysBitmask & ~(1 << bit)
            keysBitmask = next
            EmulatorBridge.shared.setKeys(next)
        }
    }
}
