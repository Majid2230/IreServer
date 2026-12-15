import AppKit

final class GameInput:NSView {
    weak var screen: GameScreen?
    var send: ((String) -> Void)?
    var onSwitch: (() -> Void)?
    var combat = true
    var playing = false
    private var pressing = false
    private var keys: [UInt16:String] = [:]
    override var isFlipped: Bool {true}
    override var acceptsFirstResponder: Bool {true}
    private static let arrows: [UInt16:String] = [123:"Left",124:"Right",125:"Down",126:"Up"]
    // Physical positions stay consistent on different macOS input sources.
    // In typing mode we use the text that macOS actually produced.
    private static let physical: [UInt16:String] = [
        13:"w",0:"a",1:"s",2:"d",
        38:"j",34:"i",37:"l",31:"o",41:"semicolon",4:"h",32:"u"
    ]
    private static let special: [UInt16:String] = [36:"Return",76:"Return",51:"BackSpace",49:"space",53:"Escape"]
    func release() {
        pressing=false
        keys.removeAll()
        send?("release")
    }
    override func resignFirstResponder() -> Bool {release(); return true}
    override func keyDown(with e:NSEvent) {
        guard playing, e.modifierFlags.intersection([.command,.option,.control]).isEmpty else {return}
        let code=e.keyCode
        if code==48 {if !e.isARepeat {onSwitch?()};return}
        if keys[code] != nil || e.isARepeat {return}
        var key=Self.arrows[code] ?? Self.special[code]
        if key==nil && combat {key=Self.physical[code]}
        if key==nil && !combat, let chars=e.characters,chars.utf8.count==1,let c=chars.first,c.isASCII && (c.isLetter || c.isNumber) {key=chars}
        if let key=key {
            keys[code]=key
            send?("key down "+key)
        }
    }
    override func keyUp(with event:NSEvent) {
        if let key=keys.removeValue(forKey:event.keyCode) {send?("key up "+key)}
    }
    func touch(_ action:String, _ point:NSPoint) {
        guard playing,let rect=screen?.gameRect,rect.width>0,rect.height>0 else {return}
        if action=="down" {
            guard rect.contains(point) else {return}
            pressing=true
        }
        guard pressing else {return}
        if action=="up" {pressing=false}
        let x=Int((32767*min(1,max(0,(point.x-rect.minX)/rect.width))).rounded())
        let y=Int((32767*min(1,max(0,(point.y-rect.minY)/rect.height))).rounded())
        send?("touch \(action) \(x) \(y)")
    }
    override func mouseDown(with e:NSEvent) {
        window?.makeFirstResponder(self)
        touch("down",convert(e.locationInWindow,from:nil))
    }
    override func mouseDragged(with e:NSEvent) {touch("drag",convert(e.locationInWindow,from:nil))}
    override func mouseUp(with e:NSEvent) {touch("up",convert(e.locationInWindow,from:nil))}
    override func rightMouseDown(with e:NSEvent) {
        guard playing else {return}
        send?("key down Escape");send?("key up Escape")
    }
    override func performKeyEquivalent(with e:NSEvent) -> Bool {
        if e.keyCode==48 && e.modifierFlags.intersection([.command,.control,.option]).isEmpty {
            keyDown(with:e);return true
        }
        return super.performKeyEquivalent(with:e)
    }
}
