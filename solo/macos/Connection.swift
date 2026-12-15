import AppKit

// All gameplay stays on the computer. No TCP port or URL handler is used.
private struct PipeClosed: Error {}
final class Connection {
    private let player = Process()
    private let outgoing = Pipe(), incoming = Pipe()
    private let writer = DispatchQueue(label: "local.ire.input", qos: .userInteractive)
    private var stopping = false
    var frame: ((Data, Int, Int) -> Void)?
    var notice: ((UInt8, String) -> Void)?
    var finished: ((Int32) -> Void)?
    private func failure(_ message:String) -> NSError {
        NSError(domain:"Ire Solo", code:1, userInfo:[NSLocalizedDescriptionKey:message])
    }
    func start(silent: Bool) throws {
        let files=FileManager.default, bundle=Bundle.main
        let base=bundle.bundleURL.deletingLastPathComponent().appendingPathComponent("Ire Solo Edition",isDirectory:true)
        guard files.isReadableFile(atPath:base.appendingPathComponent("server/scripts/android_x86/solo.py").path),
            let helper=bundle.url(forResource:"bridge",withExtension:"py") else {
            throw failure("Keep Ire Solo.app beside the Ire Solo Edition folder. If macOS asks for access to Documents, allow it to load your local game files.")
        }
        let home=files.homeDirectoryForCurrentUser.path
        let choices=[home+"/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12",
                     "/opt/homebrew/bin/python3","/usr/local/bin/python3","/usr/bin/python3"]
        guard let python=choices.first(where: { files.isExecutableFile(atPath:$0) }) else {
            throw failure("The local Python runtime is missing.")
        }
        player.executableURL=URL(fileURLWithPath:python)
        player.arguments=["-I","-B","-u",helper.path,base.path]+(silent ? ["--silent"]:[])
        var env=ProcessInfo.processInfo.environment
        env["PATH"]=home+"/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        player.environment=env
        player.currentDirectoryURL=base
        player.standardInput=outgoing
        player.standardOutput=incoming
        player.standardError=FileHandle.standardError
        try player.run()
        DispatchQueue.global(qos:.userInteractive).async { [self] in
            while autoreleasepool(invoking: readPacket) {}
            try? incoming.fileHandleForReading.close()
            try? outgoing.fileHandleForWriting.close()
            player.waitUntilExit()
            let rc=player.terminationStatus
            DispatchQueue.main.async { self.finished?(rc) }
        }
    }
    private func exact(_ count:Int) throws -> Data {
        let first=incoming.fileHandleForReading.readData(ofLength:count)
        if first.count==count {return first}
        if first.isEmpty {throw PipeClosed()}
        var copy=first
        while copy.count<count {
            let tail=incoming.fileHandleForReading.readData(ofLength:count-copy.count)
            guard !tail.isEmpty else {throw PipeClosed()}
            copy.append(tail)
        }
        return copy
    }
    private func readPacket() -> Bool {
        do {
            let packet=try exact(5)
            let kind=packet[0]
            let length=packet.dropFirst().reduce(0) { $0*256 + Int($1) }
            guard length<=32*1024*1024 else {return false}
            let body=try exact(length)
            if kind==70 {
                let prefix=body.prefix(48).split(separator:10,maxSplits:3,omittingEmptySubsequences:false)
                guard prefix.count==4,prefix[0].elementsEqual("P6".utf8),prefix[2].elementsEqual("255".utf8) else {return false}
                let size=String(decoding:prefix[1],as:UTF8.self).split(separator:" ").compactMap {Int($0)}
                guard size.count==2,(1...4096).contains(size[0]),(1...4096).contains(size[1]) else {return false}
                let start=prefix[3].startIndex
                guard body.count-start==3*size[0]*size[1] else {return false}
                let rgb=body.subdata(in:start..<body.count)
                DispatchQueue.main.sync {if !stopping {frame?(rgb,size[0],size[1])}}
            } else {
                let label=String(decoding:body,as:UTF8.self)
                DispatchQueue.main.async {self.notice?(kind,label)}
            }
            return true
        } catch {return false}
    }
    func send(_ line:String) {
        guard !stopping else {return}
        writer.async { [self] in
            try? outgoing.fileHandleForWriting.write(contentsOf: Data((line+"\n").utf8))
        }
    }
    func stop() {
        guard !stopping else {return}
        send("quit")
        stopping=true
        writer.async { [self] in try? outgoing.fileHandleForWriting.close() }
    }
}
