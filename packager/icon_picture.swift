// How macOS itself shows an app's icon: swift packager/icon_picture.swift "dist/Video Multitool.app" FOLDER → macos-light-512.png, …
import AppKit
let app = URL(fileURLWithPath: CommandLine.arguments[1]).standardizedFileURL.path     // whole: for a relative path macOS shows a blank document
let folder = URL(fileURLWithPath: CommandLine.arguments[2])
for (name, look) in [("light", NSAppearance.Name.aqua), ("dark", .darkAqua)] {
  NSAppearance(named: look)!.performAsCurrentDrawingAppearance {
    let icon = NSWorkspace.shared.icon(forFile: app)
    for side in [16, 32, 64, 128, 512] {
      let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: side, pixelsHigh: side, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
      NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
      icon.draw(in: NSRect(x: 0, y: 0, width: side, height: side)); NSGraphicsContext.restoreGraphicsState()
      try! rep.representation(using: .png, properties: [:])!.write(to: folder.appendingPathComponent("macos-\(name)-\(side).png"))
    }
  }
}
