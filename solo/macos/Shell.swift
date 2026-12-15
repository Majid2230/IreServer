import AppKit

let gold=NSColor(srgbRed:0.92,green:0.75,blue:0.49,alpha:1)
let muted=NSColor(srgbRed:0.78,green:0.75,blue:0.72,alpha:1)
let ink=NSColor(srgbRed:0.076,green:0.068,blue:0.071,alpha:1)

func text(_ s:String, _ size:CGFloat, _ color:NSColor, _ weight:NSFont.Weight = .regular) -> NSTextField {
    let t=NSTextField(labelWithString:s)
    t.font = .systemFont(ofSize:size,weight:weight)
    t.textColor=color
    t.lineBreakMode = .byTruncatingTail
    return t
}
final class Splash: NSView {
    let message=text("Opening Ire",14,muted)
    let spinner=NSProgressIndicator()
    override init(frame:NSRect) {
        super.init(frame:frame)
        wantsLayer=true
        layer?.backgroundColor=ink.cgColor
        let icon=NSImageView()
        icon.image=NSApp.applicationIconImage
        icon.imageScaling = .scaleProportionallyUpOrDown
        icon.wantsLayer=true;icon.layer?.cornerRadius=17;icon.layer?.masksToBounds=true
        icon.widthAnchor.constraint(equalToConstant:80).isActive=true
        icon.heightAnchor.constraint(equalToConstant:80).isActive=true
        let logo=text("IRE",42,gold)
        logo.font=NSFont(name:"Georgia",size:42)
        let edition=text("S O L O   E D I T I O N",11,muted,.semibold)
        spinner.style = .spinning;spinner.controlSize = .small
        spinner.isIndeterminate=true;spinner.startAnimation(nil)
        message.maximumNumberOfLines=5
        message.lineBreakMode = .byWordWrapping
        message.alignment = .center
        let line=NSStackView(views:[spinner,message]);line.spacing=9
        let title=NSStackView(views:[icon,logo,edition,line])
        title.orientation = .vertical;title.alignment = .centerX;title.spacing=3
        title.setCustomSpacing(14,after:icon);title.setCustomSpacing(28,after:edition)
        title.translatesAutoresizingMaskIntoConstraints=false
        addSubview(title)
        NSLayoutConstraint.activate([
            title.centerXAnchor.constraint(equalTo:centerXAnchor),
            title.centerYAnchor.constraint(equalTo:centerYAnchor),
            title.widthAnchor.constraint(lessThanOrEqualTo:widthAnchor,constant:-64),
            message.widthAnchor.constraint(lessThanOrEqualToConstant:460)
        ])
    }
    required init?(coder:NSCoder) {return nil}
    override func draw(_ dirtyRect:NSRect) {
        NSGradient(starting:NSColor(srgbRed:0.145,green:0.108,blue:0.095,alpha:1),ending:ink)?.draw(in:bounds,relativeCenterPosition:NSPoint(x:0,y:0.20))
    }
}
final class Bar: NSView {
    let budget=text("Solo Edition",12,gold,.medium)
    let mode=NSButton()
    let help=NSButton()
    let sound=NSButton()
    let zoom=NSButton()
    let detail=NSButton()
    static let height=CGFloat(42)
    override init(frame:NSRect) {
        super.init(frame:frame)
        wantsLayer=true;layer?.backgroundColor=ink.cgColor
        func tool(_ b:NSButton,_ symbol:String,_ name:String,_ label:String="") {
            b.title=label;b.toolTip=name;b.setAccessibilityLabel(name)
            b.image=NSImage(systemSymbolName:symbol,accessibilityDescription:name)
            b.imagePosition=label.isEmpty ? .imageOnly : .imageLeading
            b.bezelStyle = .inline;b.isBordered=false;b.contentTintColor=muted
            b.font = .systemFont(ofSize:12,weight:.medium)
            b.heightAnchor.constraint(equalToConstant:28).isActive=true
            b.widthAnchor.constraint(greaterThanOrEqualToConstant:28).isActive=true
            b.refusesFirstResponder=true
        }
        tool(mode,"gamecontroller","Switch between combat and typing with Tab"," Combat")
        tool(help,"keyboard","Show controls"," Controls")
        tool(sound,"speaker.wave.2","Mute or enable the game audio")
        tool(zoom,"arrow.up.left.and.arrow.down.right","Toggle full screen")
        tool(detail,"sparkles","Toggle sharper scaling")
        let row=NSStackView(views:[mode,help,detail,sound,zoom]);row.spacing=14
        row.translatesAutoresizingMaskIntoConstraints=false
        budget.setContentCompressionResistancePriority(.defaultLow,for:.horizontal)
        budget.translatesAutoresizingMaskIntoConstraints=false
        addSubview(row);addSubview(budget)
        NSLayoutConstraint.activate([row.centerYAnchor.constraint(equalTo:centerYAnchor),row.trailingAnchor.constraint(equalTo:trailingAnchor,constant:-12),budget.leadingAnchor.constraint(equalTo:leadingAnchor,constant:16),budget.centerYAnchor.constraint(equalTo:centerYAnchor),budget.trailingAnchor.constraint(lessThanOrEqualTo:row.leadingAnchor,constant:-10)])
    }
    required init?(coder:NSCoder) {return nil}
}

func controlsPanel() -> NSPopover {
    let pop=NSPopover(),vc=NSViewController()
    let root=NSView(frame:NSRect(x:0,y:0,width:338,height:352))
    let head=text("Player controls",17,gold,.semibold)
    head.frame=NSRect(x:19,y:306,width:295,height:28);root.addSubview(head)
    let keys=[("Click or drag","Tap or swipe"),("Right click","Android back"),("W A S D","Move · arrows also work"),("J   /   I","Green / red attack"),("L   /   O","Dodge / guard"),(";   /   H   /   U","Skill / potion / target"),("Tab","Switch to typing or combat"),("⌃ ⌘ F","Full screen"),("⌘ Q","Suspend and quit")]
    for (i,k) in keys.enumerated() {
        let a=text(k.0,13,.labelColor,.semibold),b=text(k.1,13,.secondaryLabelColor)
        a.frame=NSRect(x:20,y:273-29*i,width:114,height:20)
        b.frame=NSRect(x:136,y:273-29*i,width:197,height:20)
        root.addSubview(a);root.addSubview(b)
    }
    let note=text("Collect rewards before quitting a fight.",11,muted)
    note.frame=NSRect(x:20,y:12,width:300,height:18);root.addSubview(note)
    vc.view=root;pop.contentViewController=vc;pop.behavior = .transient
    return pop
}
