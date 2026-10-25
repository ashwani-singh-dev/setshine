// Renders Setshine's app icon from the brand mark's geometry (setshine-mark.svg,
// 24-unit grid) onto a macOS-style rounded square: surface-0 ground, a faint warm
// wash, the sun on its horizon and three reflection lines in accent.
//
//   swift make_icon.swift <output.iconset> <preview.png>
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

func color(_ hex: UInt32, _ alpha: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
            blue: CGFloat(hex & 0xFF) / 255, alpha: alpha)
}

func render(size: Int) -> CGImage {
    let s = CGFloat(size)
    let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    // Apple's grid: the shape fills 824/1024 of the canvas with a ~22.5% corner radius.
    let inset = s * 100 / 1024
    let box = CGRect(x: inset, y: inset, width: s - 2 * inset, height: s - 2 * inset)
    let shape = CGPath(roundedRect: box, cornerWidth: box.width * 0.225, cornerHeight: box.width * 0.225, transform: nil)
    ctx.addPath(shape)
    ctx.clip()
    let ground = CGGradient(colorsSpace: nil, colors: [color(0x181A1F), color(0x0C0D10)] as CFArray, locations: [0, 1])!
    ctx.drawLinearGradient(ground, start: CGPoint(x: s / 2, y: box.maxY), end: CGPoint(x: s / 2, y: box.minY), options: [])
    let wash = CGGradient(colorsSpace: nil, colors: [color(0xF4A261, 0.16), color(0xF4A261, 0)] as CFArray, locations: [0, 1])!
    ctx.drawRadialGradient(wash, startCenter: CGPoint(x: s / 2, y: s * 0.55), startRadius: 0,
                           endCenter: CGPoint(x: s / 2, y: s * 0.55), endRadius: box.width * 0.55, options: [])

    // The mark's 24-unit viewBox mapped into the middle 60% of the shape (y flipped).
    let unit = box.width * 0.60 / 24
    let ox = s / 2 - 12 * unit
    let oy = s / 2 + 13.5 * unit
    func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: ox + x * unit, y: oy - y * unit) }

    ctx.setFillColor(color(0xF4A261))
    ctx.move(to: p(5, 14))
    ctx.addArc(center: p(12, 14), radius: 7 * unit, startAngle: .pi, endAngle: 0, clockwise: true)
    ctx.closePath()
    ctx.fillPath()
    for (x, y, w, a) in [(2.0, 15.5, 20.0, 0.9), (6.0, 18.75, 12.0, 0.6), (9.5, 22.0, 5.0, 0.35)] {
        let r = CGRect(x: ox + x * unit, y: oy - (y + 1.75) * unit, width: w * unit, height: 1.75 * unit)
        ctx.setFillColor(color(0xF4A261, a))
        ctx.addPath(CGPath(roundedRect: r, cornerWidth: 0.875 * unit, cornerHeight: 0.875 * unit, transform: nil))
        ctx.fillPath()
    }
    return ctx.makeImage()!
}

func write(_ image: CGImage, to path: String) {
    let url = URL(fileURLWithPath: path) as CFURL
    let dest = CGImageDestinationCreateWithURL(url, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, image, nil)
    guard CGImageDestinationFinalize(dest) else { fatalError("could not write \(path)") }
}

let args = CommandLine.arguments
let iconset = args[1]
try FileManager.default.createDirectory(atPath: iconset, withIntermediateDirectories: true)
for base in [16, 32, 128, 256, 512] {
    write(render(size: base), to: "\(iconset)/icon_\(base)x\(base).png")
    write(render(size: base * 2), to: "\(iconset)/icon_\(base)x\(base)@2x.png")
}
if args.count > 2 { write(render(size: 512), to: args[2]) }
