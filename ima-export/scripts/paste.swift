import AppKit

let blue = NSColor(red:0.13,green:0.36,blue:0.85,alpha:1)
let ink = NSColor(red:0.09,green:0.13,blue:0.20,alpha:1)
let muted = NSColor(red:0.32,green:0.38,blue:0.47,alpha:1)
let green = NSColor(red:0.06,green:0.43,blue:0.32,alpha:1)
let amber = NSColor(red:0.65,green:0.28,blue:0.09,alpha:1)
func areaRect(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat)->NSRect {
    NSRect(x:x,y:y,width:w,height:h)
}
func fill(_ frame:NSRect,_ radius:CGFloat,_ color:NSColor,_ edge:NSColor?=nil) {
    let path=NSBezierPath(roundedRect:frame,xRadius:radius,yRadius:radius)
    color.setFill(); path.fill()
    if let stroke=edge { stroke.setStroke(); path.lineWidth=1; path.stroke() }
}
func text(_ value:String,_ frame:NSRect,_ size:CGFloat,_ color:NSColor,_ weight:NSFont.Weight = .regular,_ center:Bool=false) {
    let font=NSFont.systemFont(ofSize:size,weight:weight)
    let attrs:[NSAttributedString.Key:Any]=[.font:font,.foregroundColor:color]
    let s=value as NSString
    let extent=s.size(withAttributes:attrs)
    s.draw(at:NSPoint(x:center ? frame.midX-extent.width/2 : frame.minX,y:frame.midY-extent.height/2),withAttributes:attrs)
}
final class Panel:NSPanel {
    override var canBecomeKey:Bool {true}
}
final class Action:NSButton {
    var handler:()->Void = {}
    var primary=false, link=false
    init(_ title:String,_ frame:NSRect) {
        super.init(frame:frame)
        self.title=title; isBordered=false; target=self; action=#selector(fire)
    }
    required init?(coder:NSCoder){fatalError()}
    @objc func fire(){if isEnabled {handler()}}
    override func draw(_ dirtyRect:NSRect) {
        let bg=primary ? (isEnabled ? blue : NSColor(white:0.91,alpha:1)) : NSColor.white
        if !link {fill(bounds.insetBy(dx:1,dy:1),10,isHighlighted ? bg.blended(withFraction:0.1,of:.black)! : bg,primary ? nil : NSColor(white:0.86,alpha:1))}
        text(title,bounds,link ? 13 : 14,!isEnabled ? .gray : (link ? blue : (primary ? .white : ink)),.medium,!link)
    }
}
final class Card:NSView {
    override var isFlipped:Bool {true}
    override var acceptsFirstResponder:Bool {true}
    let open=Action("打开授权页 ↗",areaRect(28,239,113,36))
    let cancel=Action("取消",areaRect(251,239,85,36))
    let connect=Action("连接",areaRect(343,239,85,36))
    let field=areaRect(28,133,400,58)
    var config=""
    var invalid=false
    override init(frame:NSRect) {
        super.init(frame:frame)
        open.link=true; connect.primary=true; connect.isEnabled=false
        for b in [open,cancel,connect] {addSubview(b)}
        open.handler={ NSWorkspace.shared.open(URL(string:"https://ima.qq.com/agent-interface")!) }
        cancel.handler={NSApp.stopModal(withCode:.cancel)}
        connect.handler={NSApp.stopModal(withCode:.OK)}
        cancel.keyEquivalent="\u{1b}"; connect.keyEquivalent="\r"
        setAccessibilityLabel("连接你的 ima 知识库。按 Command 加 V 粘贴授权信息。")
    }
    required init?(coder:NSCoder){fatalError()}
    func receive(_ raw:String) {
        config=""
        if raw.utf8.count <= 8192 && !raw.contains("*") {
            let rows=raw.trimmingCharacters(in:.whitespacesAndNewlines)
                .replacingOccurrences(of:"\r\n",with:"\n").replacingOccurrences(of:"\r",with:"\n").components(separatedBy:"\n")
            let patterns=[#"(?i)^\s*api\s+key\s*[:：]\s*[!-~]+\s*$"#,
                          #"(?i)^\s*client\s+id\s*[:：]\s*[!-~]+\s*$"#]
            if rows.count==2 && patterns.allSatisfy({ p in rows.contains{$0.range(of:p,options:.regularExpression) != nil} }) {config=raw}
        }
        invalid=config.isEmpty
        connect.isEnabled = !invalid
        connect.needsDisplay=true; needsDisplay=true
    }
    @objc func pasteConfig(){receive(NSPasteboard.general.string(forType:.string) ?? "")}
    override func mouseDown(with e:NSEvent) {
        if field.contains(convert(e.locationInWindow,from:nil)){window?.makeFirstResponder(self)}
        else {window?.performDrag(with:e)}
    }
    override func menu(for event:NSEvent)->NSMenu? {
        guard field.contains(convert(event.locationInWindow,from:nil)) else {return nil}
        let menu=NSMenu()
        menu.addItem(withTitle:"粘贴",action:#selector(pasteConfig),keyEquivalent:"v").target=self
        return menu
    }
    override func resetCursorRects(){addCursorRect(field,cursor:.iBeam)}
    override func draw(_ dirtyRect:NSRect) {
        let ok = !config.isEmpty
        let accent=ok ? green : (invalid ? amber : blue)
        fill(bounds.insetBy(dx:0.5,dy:0.5),23,NSColor(red:0.975,green:0.982,blue:0.997,alpha:1),.white)
        text("连接你的 ima 知识库",areaRect(28,25,400,34),24,blue,.semibold)
        text("在腾讯授权页第 2 步，点 API Key 弹窗底部的「一键复制」，",areaRect(28,66,400,22),14,muted)
        text("再回到这里粘贴。",areaRect(28,89,400,22),14,muted)
        fill(field.insetBy(dx:-3,dy:-3),16,accent.withAlphaComponent(0.08))
        fill(field,13,.white,accent.withAlphaComponent(0.65))
        fill(areaRect(45,154,15,17),3,.white,accent)
        fill(areaRect(49,152,7,4),1,.white,accent)
        for y in [160,164] {fill(areaRect(49,CGFloat(y),7,1),0.5,accent)}
        text(ok ? "••••••••   ••••••••" : (invalid ? "请重新粘贴" : "在此粘贴授权信息"),areaRect(72,133,186,58),15,muted)
        let keyColor=NSColor(white:0.84,alpha:1)
        for (title,x,w) in [("⌘ Command",282,88),("V",388,26)] {
            let r=areaRect(CGFloat(x),150,CGFloat(w),24)
            fill(r,6,NSColor(white:0.985,alpha:1),keyColor)
            text(title,r,12,muted,.medium,true)
        }
        text("+",areaRect(370,150,18,24),12,muted,.regular,true)
        let info=ok ? "已识别两项信息，点击「连接」验证。" : (invalid ? "缺少授权信息。请复制 API Key 弹窗里的完整内容。" : "粘贴后隐藏内容，连接成功后保存在本机。")
        let color=(ok || invalid) ? accent : muted
        fill(areaRect(32,206,7,9),3,.clear,color)
        fill(areaRect(30,211,11,8),2,.white,color)
        text(info,areaRect(48,200,380,24),12,color)
    }
}
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
let frame=areaRect(0,0,456,298)
let panel=Panel(contentRect:frame,styleMask:[.borderless],backing:.buffered,defer:false)
panel.title="连接你的 ima 知识库"
panel.hidesOnDeactivate=false
panel.isOpaque=false; panel.backgroundColor = .clear; panel.hasShadow=true
panel.appearance=NSAppearance(named:.aqua)
let card=Card(frame:frame)
panel.contentView=card; panel.initialFirstResponder=card; panel.center()
if CommandLine.arguments.contains("--self-test") {
    precondition(!card.connect.isEnabled)
    card.receive("API Key: dummy\r\nClient ID: demo")
    precondition(card.connect.isEnabled)
    card.receive("API Key: only")
    precondition(card.invalid && card.config.isEmpty && !card.connect.isEnabled)
    card.receive("Client ID: demo\nAPI Key: dummy")
    precondition(card.connect.isEnabled)
    exit(0)
}
guard isatty(STDOUT_FILENO)==0 else {exit(2)}
let monitor=NSEvent.addLocalMonitorForEvents(matching:.keyDown) { e in
    guard e.window === panel else {return e}
    if e.modifierFlags.intersection(.deviceIndependentFlagsMask) == .command && e.charactersIgnoringModifiers=="v" {
        card.pasteConfig();return nil
    }
    if e.keyCode==53 {app.stopModal(withCode:.cancel);return nil}
    if e.keyCode==51 || e.keyCode==117 {card.receive("");card.invalid=false;return nil}
    return e
}
app.activate(ignoringOtherApps:true)
guard app.runModal(for:panel) == .OK, !card.config.isEmpty else {exit(20)}
print(card.config)
