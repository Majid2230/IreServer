import AppKit
import MetalKit
import Accelerate

/// Receives a decoded RGB frame on the main thread. The overlay uses gameRect
/// in these same top-left coordinates, independent of the screen's scale.
final class GameScreen: NSView, MTKViewDelegate {
    private var canvas = NSView()
    private var blit: IreFrameBlit?
    private var current: MTLTexture?
    private var aspect = CGFloat(4) / 3
    private let colors = CGColorSpace(name: CGColorSpace.sRGB)!
    var usesMetal: Bool { blit != nil }
    var sharpen = true { didSet { if oldValue != sharpen { canvas.needsDisplay = true } } }
    override var isFlipped: Bool { true }

    var gameRect: NSRect {
        let width = min(bounds.width, bounds.height * aspect)
        let height = width / aspect
        return NSRect(x: bounds.midX - width * 0.5, y: bounds.midY - height * 0.5,
                      width: width, height: height)
    }

    override init(frame: NSRect) {
        super.init(frame: frame)
        wantsLayer = true
        layer?.backgroundColor = NSColor.black.cgColor
        if let device = MTLCreateSystemDefaultDevice(), let program = try? IreFrameBlit(device) {
            let view = MTKView(frame: gameRect, device: device)
            view.isPaused = true
            view.enableSetNeedsDisplay = true
            view.autoResizeDrawable = true
            view.colorPixelFormat = .bgra8Unorm
            view.colorspace = colors
            view.clearColor = MTLClearColorMake(0, 0, 0, 1)
            view.delegate = self
            blit = program
            canvas = view
        } else {
            configureFallback()
        }
        canvas.frame = gameRect
        addSubview(canvas)
    }
    required init?(coder: NSCoder) { return nil }

    override func layout() {
        super.layout()
        canvas.frame = gameRect
        canvas.needsDisplay = true
    }
    override func viewDidChangeBackingProperties() {
        super.viewDidChangeBackingProperties()
        canvas.needsDisplay = true
    }

    private func configureFallback() {
        canvas.wantsLayer = true
        canvas.layer?.contentsGravity = .resize
        canvas.layer?.magnificationFilter = .linear
        canvas.layer?.minificationFilter = .trilinear
    }

    func present(_ rgb: Data, width: Int, height: Int) {
        guard (1...8192).contains(width), (1...8192).contains(height),
              rgb.count == width * height * 3 else { return }
        let newAspect = CGFloat(width) / CGFloat(height)
        if newAspect != aspect {
            aspect = newAspect
            canvas.frame = gameRect
        }
        if let program = blit {
            if let texture = program.upload(rgb, width, height) {
                current = texture
                // Multiple arrivals within a single display interval coalesce.
                canvas.needsDisplay = true
                return
            }
            // A device may disappear or fail an allocation after startup.
            canvas.removeFromSuperview()
            blit = nil
            current = nil
            canvas = NSView(frame: gameRect)
            configureFallback()
            addSubview(canvas)
        }
        if let provider = CGDataProvider(data: rgb as CFData),
           let frame = CGImage(width: width, height: height, bitsPerComponent: 8,
                               bitsPerPixel: 24, bytesPerRow: width * 3, space: colors,
                               bitmapInfo: [], provider: provider, decode: nil,
                               shouldInterpolate: true, intent: .defaultIntent) {
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            canvas.layer?.contents = frame
            CATransaction.commit()
        }
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {
        view.needsDisplay = true
    }
    func draw(in view: MTKView) {
        guard let program = blit, let image = current, let pass = view.currentRenderPassDescriptor,
              let surface = view.currentDrawable,
              let cmd = program.encode(image, pass, sharpen) else { return }
        cmd.present(surface)
        cmd.commit()
    }
}

/// The same program can also render into a test texture without a window.
fileprivate final class IreFrameBlit {
    let queue: MTLCommandQueue
    let pipeline: MTLRenderPipelineState
    private var rgba = [UInt8]()

    init?(_ device: MTLDevice) throws {
        guard let q = device.makeCommandQueue() else { return nil }
        queue = q
        let library = try device.makeLibrary(source: Self.source, options: nil)
        let desc = MTLRenderPipelineDescriptor()
        desc.vertexFunction = library.makeFunction(name: "cover")
        desc.fragmentFunction = library.makeFunction(name: "scaleRGB")
        desc.colorAttachments[0].pixelFormat = .bgra8Unorm
        pipeline = try device.makeRenderPipelineState(descriptor: desc)
    }

    func upload(_ rgb: Data, _ w: Int, _ h: Int) -> MTLTexture? {
        let desc = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm,
            width: w, height: h, mipmapped: false)
        desc.storageMode = .shared
        desc.usage = .shaderRead
        // Each submitted command retains its own immutable texture. No CPU
        // fences or overwrites of resources the GPU is still reading.
        guard let input = queue.device.makeTexture(descriptor: desc) else { return nil }
        if rgba.count != w*h*4 { rgba = [UInt8](repeating: 0, count: w*h*4) }
        let success = rgb.withUnsafeBytes { raw in
            rgba.withUnsafeMutableBytes { target -> Bool in
                var src = vImage_Buffer(data: UnsafeMutableRawPointer(mutating: raw.baseAddress!),
                    height: UInt(h), width: UInt(w), rowBytes: w*3)
                var dst = vImage_Buffer(data: target.baseAddress!,
                    height: UInt(h), width: UInt(w), rowBytes: w*4)
                guard vImageConvert_RGB888toRGBA8888(&src, nil, 255, &dst, false, 0) == 0 else { return false }
                input.replace(region: MTLRegionMake2D(0, 0, w, h), mipmapLevel: 0,
                              withBytes: target.baseAddress!, bytesPerRow: w * 4)
                return true
            }
        }
        return success ? input : nil
    }

    func encode(_ input: MTLTexture, _ pass: MTLRenderPassDescriptor,
                _ sharp: Bool) -> MTLCommandBuffer? {
        guard let cmd = queue.makeCommandBuffer(),
              let render = cmd.makeRenderCommandEncoder(descriptor: pass) else { return nil }
        render.setRenderPipelineState(pipeline)
        render.setFragmentTexture(input, index: 0)
        var mode: UInt32 = sharp ? 1 : 0
        render.setFragmentBytes(&mode, length: 4, index: 0)
        render.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        render.endEncoding()
        return cmd
    }

    private static let source = """
    #include <metal_stdlib>
    using namespace metal;
    struct Vertex { float4 pos [[position]]; float2 uv; };
    vertex Vertex cover(uint id [[vertex_id]]) {
        float2 uv = float2((id << 1) & 2, id & 2);
        return Vertex{ float4(uv * float2(2, -2) + float2(-1, 1), 0, 1), uv };
    }
    fragment half4 scaleRGB(Vertex v [[stage_in]], texture2d<half> tex [[texture(0)]],
                            constant uint &sharp [[buffer(0)]]) {
        constexpr sampler s(coord::normalized, address::clamp_to_edge, filter::linear);
        half3 base = tex.sample(s, v.uv).rgb;
        if (!sharp) return half4(base, 1);
        // Separable Catmull-Rom. Combine the two positive middle weights so
        // linear sampling resolves a 4x4 neighborhood in nine reads.
        float2 size = float2(tex.get_width(), tex.get_height());
        float2 src = v.uv * size;
        float2 center = floor(src - 0.5) + 0.5;
        float2 t = src - center;
        float2 w0 = t * (-0.5 + t * (1.0 - 0.5 * t));
        float2 w2 = t * (0.5 + t * (2.0 - 1.5 * t));
        float2 w3 = t * t * (0.5 * t - 0.5);
        float2 wm = 1.0 - w0 - w3;
        float2 uv0 = (center - 1.0) / size;
        float2 uvm = (center + w2 / wm) / size;
        float2 uv3 = (center + 2.0) / size;
        float3 xs = float3(uv0.x, uvm.x, uv3.x);
        float3 ys = float3(uv0.y, uvm.y, uv3.y);
        half3 wx = half3(w0.x, wm.x, w3.x);
        half3 wy = half3(w0.y, wm.y, w3.y);
        half3 value = half3(0);
        for (int y = 0; y < 3; ++y) {
            for (int x = 0; x < 3; ++x)
                value += tex.sample(s, float2(xs[x], ys[y])).rgb * (wx[x] * wy[y]);
        }
        // Bound interpolation halos and add local contrast only on magnification.
        // Blend on luminance so small text and dark armour retain their colours.
        half3 pixel=base+clamp(value-base, half3(-0.065h), half3(0.065h));
        float scale=1.0 / max(0.0001, abs(dfdx(src.x)));
        half gain=half(smoothstep(1.0, 1.95, scale));
        float2 dx=float2(0.93/size.x,0), dy=float2(0,0.93/size.y);
        half3 n=tex.sample(s,v.uv-dy).rgb;
        half3 w=tex.sample(s,v.uv-dx).rgb;
        half3 e=tex.sample(s,v.uv+dx).rgb;
        half3 z=tex.sample(s,v.uv+dy).rgb;
        half3 low=min(pixel,min(min(n,z),min(w,e)));
        half3 high=max(pixel,max(max(n,z),max(w,e)));
        half3 yWeights=half3(0.213h,0.715h,0.072h);
        half range=dot(high-low,yWeights);
        half residual=dot(base-(n+w+e+z)*0.25h,yWeights);
        half strength=(0.62h-0.40h*smoothstep(0.08h,0.55h,range))*gain;
        half limit=min(0.044h,range*0.14h);
        half3 crisp=clamp(pixel+clamp(residual*strength,-limit,limit),low,high);
        return half4(saturate(crisp),1);
    }
    """
}
