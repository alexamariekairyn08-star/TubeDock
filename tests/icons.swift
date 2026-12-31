import AppKit
for n in [16,32,48,128] {
    let rep=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
    let gc=NSGraphicsContext(bitmapImageRep:rep)!
    NSGraphicsContext.current=gc
    let ctx=gc.cgContext
    ctx.scaleBy(x:CGFloat(n)/32,y:CGFloat(n)/32)
    ctx.move(to:CGPoint(x:1,y:21))
    ctx.addQuadCurve(to:CGPoint(x:5,y:26),control:CGPoint(x:1,y:25))
    ctx.addLine(to:CGPoint(x:21,y:31))
    ctx.addQuadCurve(to:CGPoint(x:31,y:25),control:CGPoint(x:31,y:33))
    ctx.addLine(to:CGPoint(x:31,y:11))
    ctx.addQuadCurve(to:CGPoint(x:27,y:6),control:CGPoint(x:31,y:7))
    ctx.addLine(to:CGPoint(x:11,y:1))
    ctx.addQuadCurve(to:CGPoint(x:1,y:7),control:CGPoint(x:1,y:-1))
    ctx.closePath()
    ctx.clip()
    let colors = [NSColor(srgbRed:0.1,green:0.76,blue:1,alpha:1).cgColor,NSColor(srgbRed:0,green:0.28,blue:0.89,alpha:1).cgColor] as CFArray
    let gradient = CGGradient(colorsSpace:CGColorSpaceCreateDeviceRGB(),colors:colors,locations:nil)!
    ctx.drawLinearGradient(gradient,start:CGPoint(x:9,y:32),end:CGPoint(x:23,y:0),options:[])
    ctx.setFillColor(NSColor(white:1,alpha:0.12).cgColor)
    ctx.fill(CGRect(x:22,y:0,width:10,height:32))
    ctx.setStrokeColor(NSColor.white.cgColor)
    ctx.setLineCap(.round);ctx.setLineJoin(.round);ctx.setLineWidth(3)
    ctx.move(to:CGPoint(x:16,y:25));ctx.addLine(to:CGPoint(x:16,y:9))
    ctx.move(to:CGPoint(x:10,y:15));ctx.addLine(to:CGPoint(x:16,y:9));ctx.addLine(to:CGPoint(x:22,y:15))
    ctx.strokePath()
    try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"extension/icon\(n).png"))
}
