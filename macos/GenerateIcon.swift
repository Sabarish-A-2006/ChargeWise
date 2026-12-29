import Cocoa
import Foundation

// Renders a crisp, Apple-HIG-proportioned ChargeWise AI app icon (1024x1024 PNG)
// Brand palette: #080B10 background, #101720 inner depth, #A3FF68 -> #36D6B5 accent gradient.

let size: CGFloat = 1024
let rect = CGRect(x: 0, y: 0, width: size, height: size)

guard let rep = NSBitmapImageRep(
    bitmapDataPlanes: nil,
    pixelsWide: Int(size),
    pixelsHigh: Int(size),
    bitsPerSample: 8,
    samplesPerPixel: 4,
    hasAlpha: true,
    isPlanar: false,
    colorSpaceName: .deviceRGB,
    bytesPerRow: 0,
    bitsPerPixel: 0
) else {
    fputs("Failed to allocate bitmap\n", stderr)
    exit(1)
}

NSGraphicsContext.saveGraphicsState()
guard let nsCtx = NSGraphicsContext(bitmapImageRep: rep) else {
    fputs("Failed to create graphics context\n", stderr)
    exit(1)
}
NSGraphicsContext.current = nsCtx
let ctx = nsCtx.cgContext
ctx.setAllowsAntialiasing(true)
ctx.setShouldAntialias(true)
ctx.interpolationQuality = .high

func rgba(_ hex: UInt32, _ alpha: CGFloat = 1.0) -> CGColor {
    let r = CGFloat((hex >> 16) & 0xFF) / 255.0
    let g = CGFloat((hex >> 8) & 0xFF) / 255.0
    let b = CGFloat(hex & 0xFF) / 255.0
    return CGColor(red: r, green: g, blue: b, alpha: alpha)
}

// Clear transparent canvas
ctx.clear(rect)

// Apple macOS icon safe inset & continuous rounded squircle
let inset: CGFloat = 100
let iconRect = rect.insetBy(dx: inset, dy: inset)
let cornerRadius: CGFloat = 185
let squircle = CGPath(roundedRect: iconRect, cornerWidth: cornerRadius, cornerHeight: cornerRadius, transform: nil)

// Subtle drop shadow under the squircle
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -18), blur: 36, color: rgba(0x000000, 0.45))
ctx.addPath(squircle)
ctx.setFillColor(rgba(0x080B10, 1.0))
ctx.fillPath()
ctx.restoreGState()

// Clip to squircle for all interior artwork
ctx.saveGState()
ctx.addPath(squircle)
ctx.clip()

let cs = CGColorSpaceCreateDeviceRGB()

// 1. Deep obsidian vertical gradient background (#121B26 -> #070A0F)
if let bgGrad = CGGradient(
    colorsSpace: cs,
    colors: [rgba(0x141F2B, 1.0), rgba(0x0B1017, 1.0), rgba(0x06090D, 1.0)] as CFArray,
    locations: [0.0, 0.55, 1.0]
) {
    ctx.drawLinearGradient(
        bgGrad,
        start: CGPoint(x: size / 2, y: iconRect.maxY),
        end: CGPoint(x: size / 2, y: iconRect.minY),
        options: []
    )
}

// 2. Soft ambient emerald/lime radial glow behind the bolt
if let glowGrad = CGGradient(
    colorsSpace: cs,
    colors: [rgba(0xA3FF68, 0.28), rgba(0x36D6B5, 0.14), rgba(0x080B10, 0.0)] as CFArray,
    locations: [0.0, 0.45, 1.0]
) {
    ctx.drawRadialGradient(
        glowGrad,
        startCenter: CGPoint(x: size / 2, y: size / 2 + 12),
        startRadius: 20,
        endCenter: CGPoint(x: size / 2, y: size / 2 + 12),
        endRadius: 340,
        options: []
    )
}

// 3. Outer subtle battery charge track ring
let center = CGPoint(x: size / 2, y: size / 2)
let ringRadius: CGFloat = 258
let ringWidth: CGFloat = 40

ctx.saveGState()
ctx.setLineWidth(ringWidth)
ctx.setLineCap(.round)
ctx.addArc(center: center, radius: ringRadius, startAngle: 0, endAngle: .pi * 2, clockwise: false)
ctx.setStrokeColor(rgba(0xF4F7FA, 0.08))
ctx.strokePath()
ctx.restoreGState()

// 4. Active glowing charge progress arc (~82% arc starting at 12 o'clock)
let startAngle = CGFloat.pi / 2
let sweepAngle = CGFloat.pi * 2 * 0.80
let endAngle = startAngle - sweepAngle
let arcPath = CGMutablePath()
arcPath.addArc(center: center, radius: ringRadius, startAngle: startAngle, endAngle: endAngle, clockwise: true)
let strokedArc = arcPath.copy(strokingWithWidth: ringWidth, lineCap: .round, lineJoin: .round, miterLimit: 10)

ctx.saveGState()
ctx.setShadow(offset: .zero, blur: 28, color: rgba(0xA3FF68, 0.42))
ctx.addPath(strokedArc)
ctx.clip()
if let ringGrad = CGGradient(
    colorsSpace: cs,
    colors: [rgba(0xA3FF68, 1.0), rgba(0x52F0A0, 1.0), rgba(0x36D6B5, 1.0)] as CFArray,
    locations: [0.0, 0.5, 1.0]
) {
    ctx.drawLinearGradient(
        ringGrad,
        start: CGPoint(x: center.x - ringRadius, y: center.y + ringRadius),
        end: CGPoint(x: center.x + ringRadius, y: center.y - ringRadius),
        options: []
    )
}
ctx.restoreGState()

// 5. Minimal amber target indicator dot at the tip of the 80% arc
let tipX = center.x + cos(endAngle) * ringRadius
let tipY = center.y + sin(endAngle) * ringRadius
ctx.saveGState()
ctx.addArc(center: CGPoint(x: tipX, y: tipY), radius: 14, startAngle: 0, endAngle: .pi * 2, clockwise: false)
ctx.setFillColor(rgba(0x080B10, 1.0))
ctx.fillPath()
ctx.addArc(center: CGPoint(x: tipX, y: tipY), radius: 9, startAngle: 0, endAngle: .pi * 2, clockwise: false)
ctx.setFillColor(rgba(0xF4F7FA, 0.95))
ctx.fillPath()
ctx.restoreGState()

// 6. Central bold lightning bolt (matching ChargeWise AI web mark, CoreGraphics Y-up)
let bolt = CGMutablePath()
bolt.move(to: CGPoint(x: center.x + 28, y: center.y + 168))
bolt.addLine(to: CGPoint(x: center.x - 118, y: center.y - 16))
bolt.addLine(to: CGPoint(x: center.x - 12, y: center.y - 16))
bolt.addLine(to: CGPoint(x: center.x - 32, y: center.y - 168))
bolt.addLine(to: CGPoint(x: center.x + 118, y: center.y + 18))
bolt.addLine(to: CGPoint(x: center.x + 10, y: center.y + 18))
bolt.closeSubpath()

// Soft neon halo behind bolt
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -4), blur: 34, color: rgba(0xA3FF68, 0.55))
ctx.addPath(bolt)
ctx.setFillColor(rgba(0xA3FF68, 1.0))
ctx.fillPath()
ctx.restoreGState()

// Gradient fill inside bolt
ctx.saveGState()
ctx.addPath(bolt)
ctx.clip()
if let boltGrad = CGGradient(
    colorsSpace: cs,
    colors: [rgba(0xD8FFB8, 1.0), rgba(0xA3FF68, 1.0), rgba(0x36D6B5, 1.0)] as CFArray,
    locations: [0.0, 0.42, 1.0]
) {
    ctx.drawLinearGradient(
        boltGrad,
        start: CGPoint(x: center.x - 40, y: center.y + 170),
        end: CGPoint(x: center.x + 50, y: center.y - 170),
        options: []
    )
}
ctx.restoreGState()

// Crisp specular inner border inside squircle edge
ctx.saveGState()
ctx.addPath(squircle)
ctx.setLineWidth(4)
ctx.setStrokeColor(rgba(0xA3FF68, 0.24))
ctx.strokePath()
ctx.restoreGState()

ctx.restoreGState() // end squircle clip
NSGraphicsContext.restoreGraphicsState()

guard let pngData = rep.representation(using: .png, properties: [:]) else {
    fputs("Failed to encode PNG\n", stderr)
    exit(1)
}

let outPath = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "AppIcon_1024.png"
let outURL = URL(fileURLWithPath: outPath)
try pngData.write(to: outURL)
print("Generated icon:", outPath)
