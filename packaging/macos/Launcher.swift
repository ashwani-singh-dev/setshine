// Setshine.app's executable.
//
// Starts the Python app (`python -m setshine app`) as a child process and stays
// alive until it exits. Because Setshine.app is the responsible process, macOS
// asks for and records microphone access for Setshine — using this bundle's
// NSMicrophoneUsageDescription — instead of for whichever terminal ran it.
// The launcher itself has no Dock icon (LSUIElement); the window process shows
// Setshine's name and icon.
import AppKit
import Foundation

func fail(_ message: String, _ detail: String) -> Never {
    NSApplication.shared.setActivationPolicy(.regular)
    NSApplication.shared.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.messageText = message
    alert.informativeText = detail
    alert.alertStyle = .warning
    alert.runModal()
    exit(1)
}

let info = Bundle.main.infoDictionary ?? [:]
guard let python = info["SetshinePython"] as? String, let root = info["SetshineRoot"] as? String else {
    fail("Setshine can't start.", "This copy of the app is missing its configuration. Rebuild it with `make app`.")
}
guard FileManager.default.isExecutableFile(atPath: python) else {
    fail("Setshine can't find its Python environment.",
         "Expected it at \(python). Rebuild the app with `make app` in the Setshine source folder.")
}

let child = Process()
child.executableURL = URL(fileURLWithPath: python)
child.arguments = ["-m", "setshine", "app"]
child.currentDirectoryURL = URL(fileURLWithPath: root)
var env = ProcessInfo.processInfo.environment
// Apps launched from Finder get a minimal PATH; Setshine needs Homebrew's whisper-cli.
env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
env["SETSHINE_APP_BUNDLE"] = Bundle.main.bundlePath
child.environment = env
child.terminationHandler = { process in exit(process.terminationStatus) }

// Forward quit signals so the window process can shut down cleanly.
var signalSources: [DispatchSourceSignal] = []
for sig in [SIGTERM, SIGINT, SIGHUP] {
    signal(sig, SIG_IGN)
    let source = DispatchSource.makeSignalSource(signal: sig, queue: .main)
    source.setEventHandler { if child.isRunning { kill(child.processIdentifier, sig) } }
    source.resume()
    signalSources.append(source)
}

do {
    try child.run()
} catch {
    fail("Setshine can't start.", error.localizedDescription)
}
dispatchMain()
