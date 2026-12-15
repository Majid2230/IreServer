import AppKit

final class Player:NSObject,NSApplicationDelegate,NSWindowDelegate {
    let connection=Connection()
    var window:NSWindow!
    var screen:GameScreen!
    var input:GameInput!
    var loading:Splash!
    var bar:Bar!
    var help:NSPopover?
    var running=false,stopping=false
    var silent=CommandLine.arguments.contains("--silent")
    var failure:String?
    var lastSize=NSSize.zero
    var firstFrame=true
    var hideBar=false

    func menu() {
        let menu=NSMenu()
        func section(_ title:String) -> NSMenu {
            let m=NSMenu(title:title)
            let parent=menu.addItem(withTitle:title,action:nil,keyEquivalent:"")
            parent.submenu=m
            return m
        }
        func command(_ m:NSMenu,_ title:String,_ selector:Selector,_ key:String="",_ flags:NSEvent.ModifierFlags = .command) {
            let item=m.addItem(withTitle:title,action:selector,keyEquivalent:key)
            item.keyEquivalentModifierMask=flags;item.target=self
        }
        let game=section("Ire Solo"),view=section("View"),win=section("Window")
        command(game,"Player Controls",#selector(controls),"/")
        game.addItem(.separator())
        game.addItem(withTitle:"Hide Ire Solo",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        game.addItem(withTitle:"Quit Ire Solo",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        command(view,"Switch Typing and Combat",#selector(toggleMode),"t")
        command(view,"Toggle Sound",#selector(toggleAudio),"m",[.command,.shift])
        command(view,"Toggle Sharpening",#selector(toggleSharpen),"s",[.command,.shift])
        command(view,"Show or Hide Control Bar",#selector(toggleBar),"b")
        view.addItem(.separator())
        command(view,"Actual Size",#selector(resetSize),"1")
        command(view,"Toggle Full Screen",#selector(fullScreen),"f",[.command,.control])
        win.addItem(withTitle:"Minimize",action:#selector(NSWindow.miniaturize(_:)),keyEquivalent:"m")
        win.addItem(withTitle:"Close",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        NSApp.mainMenu=menu
    }
    func applicationDidFinishLaunching(_ notification:Notification) {
        NSApp.appearance=NSAppearance(named:.darkAqua)
        menu()
        let available=NSScreen.main?.visibleFrame ?? NSRect(x:0,y:0,width:1152,height:848)
        let w=max(560,min(1120,available.width*0.9, (available.height-122)*4/3).rounded(.down))
        let bounds=NSRect(x:0,y:0,width:w,height:0.75*w+Bar.height)
        window=NSWindow(contentRect:bounds,styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.backgroundColor=ink
        window.delegate=self
        window.isReleasedWhenClosed=false
        window.contentMinSize=NSSize(width:540,height:405+Bar.height)
        window.collectionBehavior = [.fullScreenPrimary]
        window.title="Ire  ·  Solo Edition"
        window.center()
        let root=window.contentView!
        screen=GameScreen(frame:bounds)
        input=GameInput(frame:bounds)
        input.screen=screen
        input.send={ [weak self] line in self?.connection.send(line) }
        input.onSwitch={ [weak self] in self?.toggleMode() }
        bar=Bar(frame:bounds)
        for pair:(NSButton,Selector) in [(bar.mode,#selector(toggleMode)),(bar.help,#selector(controls)),(bar.sound,#selector(toggleAudio)),(bar.detail,#selector(toggleSharpen)),(bar.zoom,#selector(fullScreen))] {
            pair.0.target=self;pair.0.action=pair.1
        }
        refreshIcons()
        loading=Splash(frame:bounds)
        for v in [screen as NSView,input as NSView,bar as NSView,loading as NSView] {root.addSubview(v)}
        layout()
        window.makeFirstResponder(input)
        connection.notice = { [weak self] k,s in
            guard let a=self,!a.stopping else{return}
            if k==83 {a.loading.message.stringValue=s}
            if k==69 {a.failure=s}
            if k==66 {a.bar.budget.stringValue=s.isEmpty ? "Solo Edition" : s.replacingOccurrences(of:"Virtual shop    ",with:"Virtual shop   ·   ")}
        }
        connection.frame = {[weak self] rgb,w,h in
            guard let a=self else{return}
            a.screen.present(rgb,width:w,height:h)
            if a.firstFrame {
                a.firstFrame=false;a.loading.spinner.stopAnimation(nil)
                a.loading.isHidden=true;a.input.playing=true
                a.lastSize=NSSize(width:w,height:h)
                a.window.makeFirstResponder(a.input)
                a.window.title="Ire  ·  Solo Edition"
                #if MAC_TEST
                a.readyForTest(w,h)
                #endif
            }
            #if MAC_TEST
            a.observeFrame(rgb,w,h)
            #endif
        }
        connection.finished = { [weak self] code in
            guard let a=self else{return}
            a.running=false
            if a.stopping {NSApp.terminate(nil)}
            else {a.showFailure(a.failure ?? "The player stopped. Check Docker Desktop and reopen Ire.")}
        }
        #if MAC_TEST
        window.orderBack(nil)
        #else
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        #endif
        #if MAC_TEST
        if CommandLine.arguments.contains("--offline") {
            let pixels=try! Data(contentsOf:URL(fileURLWithPath:"test.ppm")).suffix(800*600*3)
            self.input.playing = true
            self.readyForTest(800,600)
            self.screen.present(Data(pixels),width:800,height:600)
            print("Mac keyboard test passed")
            exit(0)
        }
        #endif
        do {try connection.start(silent:silent);running=true}
        catch {showFailure(error.localizedDescription)}
    }
    func layout() {
        guard let root=window?.contentView,let screen=screen,let input=input,let bar=bar,let loading=loading else{return}
        let bounds=root.bounds
        let h=hideBar ? 0 : Bar.height
        bar.frame=NSRect(x:0,y:0,width:bounds.width,height:Bar.height)
        bar.isHidden=hideBar
        screen.frame=NSRect(x:0,y:h,width:bounds.width,height:max(0,bounds.height-h))
        input.frame=screen.frame
        loading.frame=bounds
    }
    func windowDidResize(_ notification:Notification){layout()}
    func windowDidResignKey(_ notification:Notification){input?.release()}
    func applicationDidResignActive(_ notification:Notification){input?.release()}
    func showFailure(_ message:String) {
        loading.spinner.stopAnimation(nil)
        loading.spinner.isHidden=true
        loading.message.stringValue=message
        loading.isHidden=false
        input.playing=false
        window.title="Ire  ·  Unable to start"
        #if MAC_TEST
        print("TEST ERROR",message);exit(1)
        #endif
    }
    @objc func toggleMode() {
        guard input.playing else{return}
        input.release()
        input.combat.toggle()
        connection.send(input.combat ? "combat":"typing")
        refreshIcons()
        window.makeFirstResponder(input)
    }
    @objc func controls() {
        if help?.isShown==true {help?.performClose(nil);return}
        input.release()
        let pop=controlsPanel()
        help=pop
        if hideBar {toggleBar()}
        pop.show(relativeTo:bar.help.bounds,of:bar.help,preferredEdge:.maxY)
    }
    func refreshIcons() {
        bar.mode.title=input.combat ? " Combat":" Typing"
        bar.mode.image=NSImage(systemSymbolName:input.combat ? "gamecontroller":"character.cursor.ibeam",accessibilityDescription:nil)
        bar.mode.contentTintColor=gold
        bar.detail.contentTintColor=screen.sharpen && screen.usesMetal ? gold:muted
        bar.detail.isHidden = !screen.usesMetal
        bar.detail.toolTip = screen.sharpen ? "Turn off sharpening" : "Turn on sharpening"
        bar.sound.image=NSImage(systemSymbolName:silent ? "speaker.slash":"speaker.wave.2",accessibilityDescription:silent ? "Enable audio":"Mute audio")
    }
    @objc func toggleAudio(){silent.toggle();connection.send(silent ? "mute":"sound");refreshIcons()}
    @objc func toggleSharpen(){screen.sharpen.toggle();refreshIcons()}
    @objc func toggleBar(){hideBar.toggle();layout()}
    @objc func fullScreen(){window.toggleFullScreen(nil)}
    @objc func resetSize(){
        if !window.styleMask.contains(.fullScreen) && lastSize.width>0 {
            window.setContentSize(NSSize(width:lastSize.width,height:lastSize.height+(hideBar ? 0 : Bar.height)));window.center()
        }
    }
    func windowShouldClose(_ sender:NSWindow) -> Bool {NSApp.terminate(nil);return false}
    func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply {
        if !running {return .terminateNow}
        if !stopping {
            stopping=true
            input.release();input.playing=false
            loading.isHidden=false;loading.spinner.startAnimation(nil)
            loading.message.stringValue="Suspending the game and backing up your save"
            connection.stop()
        }
        return .terminateCancel
    }
}
signal(SIGPIPE,SIG_IGN)
let app=NSApplication.shared
#if MAC_TEST
app.setActivationPolicy(.prohibited)
#else
app.setActivationPolicy(.regular)
#endif
let player=Player()
app.delegate=player
app.run()
