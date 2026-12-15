import AppKit
var last=0.0, count=0
extension Player {
    func readyForTest(_ w:Int,_ h:Int) {
        precondition(w==800 && h==600)
        print("First frame",w,h,screen.usesMetal,screen.gameRect)
        window.setContentSize(NSSize(width:965,height:600+Bar.height))
        toggleMode()
        assert(!input.combat)
        toggleMode()
        toggleSharpen()
        toggleSharpen()
        toggleBar()
        toggleBar()
        let pos=screen.gameRect
        print("Adjusted",pos)
        let saved=input.send
        var reports=[String]()
        input.send={reports.append($0)}
        let event = { (code:UInt16,letter:String,type:NSEvent.EventType) -> NSEvent in
          return NSEvent.keyEvent(with:type,location:.zero,modifierFlags:[],timestamp:1,windowNumber:0,context:nil,characters:letter,charactersIgnoringModifiers:letter,isARepeat:false,keyCode:code)!
        }
        let keymap:[(UInt16,String,String)]=[(13,"w","w"),(0,"a","a"),(1,"s","s"),(2,"d","d"),(38,"j","j"),(34,"i","i"),(37,"l","l"),(31,"o","o"),(41,";","semicolon"),(4,"h","h"),(32,"u","u"),(126,"","Up")]
        for (code,letter,label) in keymap {
            reports.removeAll()
            input.keyDown(with:event(code,letter,.keyDown))
            input.keyUp(with:event(code,letter,.keyUp))
            precondition(reports == ["key down "+label,"key up "+label])
        }
        reports.removeAll()
        input.keyDown(with:event(13,"w",.keyDown))
        input.keyDown(with:event(38,"j",.keyDown))
        input.keyUp(with:event(38,"j",.keyUp))
        input.keyUp(with:event(13,"w",.keyUp))
        input.touch("down",NSPoint(x:0,y:0))
        input.touch("down",NSPoint(x:pos.midX,y:pos.midY))
        input.touch("drag",NSPoint(x:1300,y:999))
        input.touch("up",NSPoint(x:pos.midX,y:pos.midY))
        print(reports)
        precondition(reports==["key down w","key down j","key up j","key up w","touch down 16384 16384","touch drag 32767 32767","touch up 16384 16384"])
        input.send=saved
        if CommandLine.arguments.contains("--soundtest") {
            self.toggleAudio()
            DispatchQueue.main.asyncAfter(deadline:.now()+2.2) {self.toggleAudio()}
        }
        precondition(pos.minX>70 && pos.height==600 && input.combat && screen.sharpen)
        DispatchQueue.main.asyncAfter(deadline:.now()+1.6) {
            if CommandLine.arguments.contains("--title") {
                let point=NSPoint(x:pos.midX,y:pos.height*0.87)
                self.input.touch("down",point)
                DispatchQueue.main.asyncAfter(deadline:.now()+0.18) {self.input.touch("up",point)}
            }
        }
        DispatchQueue.main.asyncAfter(deadline:.now()+5) {NSApp.terminate(nil)}
    }
    func observeFrame(_ rgb:Data,_ w:Int,_ h:Int) {
        let t=ProcessInfo.processInfo.systemUptime
        count+=1
        if t-last>1.0 {
            let out=URL(fileURLWithPath:FileManager.default.currentDirectoryPath).appendingPathComponent("test.ppm")
            var frame=Data("P6\n\(w) \(h)\n255\n".utf8);frame.append(rgb)
            try! frame.write(to:out,options:.atomic)
            print("Frames",count)
            count=0;last=t;fflush(stdout)
        }
    }
}
