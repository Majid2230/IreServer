package dev.armbat

import android.app.Activity
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.view.InputDevice
import android.view.MotionEvent
import android.hardware.input.InputManager
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.widget.TextView
import java.io.File
import java.io.FileOutputStream
import java.security.MessageDigest

/** One bundled game. All files live inside this installation and there is no file picker. */
class OfflineActivity : Activity() {
    private lateinit var guest: GuestLauncher
    private var ready = false
    private var active = false
    private var submitted = false
    private var pressed = false
    private lateinit var progress: TextView

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        progress = TextView(this).apply {
            setBackgroundColor(Color.BLACK)
            setTextColor(Color.rgb(222,190,132))
            textSize = 18f
            gravity = Gravity.CENTER
            text = "Opening ire_slop…"
        }
        setContentView(progress)
        GuestStorage.init(this)
        GuestDexRuntime.initialize(applicationContext)
        GuestPendingIntents.host = applicationContext
        ArmbatLog.init(applicationContext)
        guest = GuestLauncher(this)
        guest.onFinished = { finish() }
        guest.onStage = { stage -> runOnUiThread {
            progress.text = when(stage) {
                LaunchStage.RESOURCES -> "Loading the world…"
                LaunchStage.ACTIVITY, LaunchStage.SURFACE, LaunchStage.READY -> "Starting the game…"
                else -> "Preparing the game…"
            }
        } }
        Thread({
            try {
                install()
                runOnUiThread { ready = true; begin() }
            } catch (error: Exception) {
                runOnUiThread { failure("Could not prepare the game. Check available storage and reopen ire_slop.") }
            }
        }, "Ire game preparation").apply { isDaemon = true }.start()
    }

    private fun failure(message: String) {
        if (isFinishing || isDestroyed) return
        if (progress.parent == null) setContentView(progress)
        progress.text = message + "\nTap to close."
        progress.setOnClickListener { finish() }
    }

    /** Validate an existing install each time, including when updating the outer APK. */
    private fun install() {
        val target = GuestStorage.game()
        val buffer = ByteArray(256 * 1024)
        fun digest(file: File): String {
            val sha = MessageDigest.getInstance("SHA-256")
            file.inputStream().buffered().use { input ->
                while (true) {
                    val length = input.read(buffer)
                    if (length < 0) break
                    sha.update(buffer, 0, length)
                }
            }
            return sha.digest().joinToString("") { "%02x".format(it) }
        }
        if (target.isFile && target.length() == GAME_BYTES && digest(target) == GAME_DIGEST) {
            check(target.setReadOnly() || !target.canWrite())
            return
        }
        val temp = File.createTempFile("game-", ".part", filesDir)
        try {
            assets.open("ire-game.apk").use { source ->
                FileOutputStream(temp).use { output ->
                    check(temp.setReadOnly())
                    while (true) {
                        val count = source.read(buffer)
                        if (count < 0) break
                        output.write(buffer,0,count)
                    }
                    output.fd.sync()
                }
            }
            check(temp.length() == GAME_BYTES && digest(temp) == GAME_DIGEST)
            android.system.Os.rename(temp.absolutePath, target.absolutePath)
        } finally {
            temp.delete()
        }
    }

    private fun begin() {
        if (!active || !ready || submitted || isDestroyed || isFinishing) return
        submitted = true
        guest.launch(GuestStorage.game().absolutePath) { error ->
            if (error != null) failure("This phone could not start the game.\n$error")
        }
    }

    private fun hideBars() {
        window.insetsController?.apply {
            systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsets.Type.systemBars())
        }
    }

    override fun onResume() {
        super.onResume()
        active = true
        IrePad.attach(this)
        getSystemService(InputManager::class.java)?.registerInputDeviceListener(IrePad, null)
        hideBars()
        guest.resume()
        begin()
    }

    override fun onPause() {
        active = false
        getSystemService(InputManager::class.java)?.unregisterInputDeviceListener(IrePad)
        IrePad.detach()
        guest.pause()
        super.onPause()
    }

    override fun onWindowFocusChanged(focused: Boolean) {
        super.onWindowFocusChanged(focused)
        if (focused) hideBars() else IrePad.clear()
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        guest.onConfigurationChanged(newConfig)
    }

    fun pointerTouch(event: MotionEvent) {
        if(active && hasWindowFocus()) super.dispatchTouchEvent(event)
    }
    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        IrePad.real(event.actionMasked)
        return super.dispatchTouchEvent(event)
    }
    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        if (active && hasWindowFocus() && IrePad.move(event)) return true
        return super.dispatchGenericMotionEvent(event)
    }
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (active && hasWindowFocus() && IrePad.key(event)) return true
        if (event.keyCode == KeyEvent.KEYCODE_BACK) {
            if (event.action == KeyEvent.ACTION_DOWN) {
                pressed = guest.pressBack()
                if (pressed) return true
            } else if (pressed) {
                pressed = false
                return true
            }
        }
        return super.dispatchKeyEvent(event)
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (!guest.pressBack()) super.onBackPressed()
    }
    override fun onDestroy() {
        guest.destroy()
        super.onDestroy()
    }
    override fun finishFromChild(child: Activity) {
        if (!guest.finishGuestActivity(child)) finish()
    }
    override fun startActivityFromChild(child: Activity, intent: Intent, requestCode: Int) {
        guest.startGuestActivity(intent,requestCode)
    }
    override fun startActivityFromChild(child: Activity, intent: Intent, requestCode: Int, options: Bundle?) {
        guest.startGuestActivity(intent,requestCode)
    }
}

// All pointer dispatch stays on the UI thread. The overlay never receives taps.
private class MenuPointer(private val host: OfflineActivity) : android.graphics.drawable.Drawable(), Runnable {
    private val window get() = host.window.decorView
    private val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
    // Unity renders in a separate SurfaceView. A non-focusable in-app panel
    // keeps the pointer above that layer without intercepting touches or keys.
    private val icon=android.widget.ImageView(host).apply { setImageDrawable(this@MenuPointer) }
    private val panel=android.widget.PopupWindow(icon,1,1,false).apply {
        isTouchable=false
        isFocusable=false
        isOutsideTouchable=false
        isClippingEnabled=false
        animationStyle=0
        inputMethodMode=android.widget.PopupWindow.INPUT_METHOD_NOT_NEEDED
        setIsLaidOutInScreen(true)
    }
    private val origin=IntArray(2)
    private fun place() {
        window.getLocationOnScreen(origin)
        val half=(window.height*.038f).toInt().coerceAtLeast(13)
        val left=origin[0]+x.toInt()-half
        val top=origin[1]+y.toInt()-half
        if(!panel.isShowing){
            panel.width=2*half
            panel.height=2*half
            panel.showAtLocation(window,Gravity.TOP or Gravity.LEFT,left,top)
        } else panel.update(left,top,2*half,2*half)
    }
    private val clock get() = android.os.SystemClock.uptimeMillis()
    private var x=0f
    private var y=0f
    @Volatile private var vx=0f
    @Volatile private var vy=0f
    private var since=0L
    private var last=0L
    private var opened=false
    private var mode=-1
    private var releaseAt=0L
    private var touch=false
    private var running=false
    private var visibleUntil=0L
    val visible get() = opened && mode==IrePad.screen
    val moving get() = vx!=0f || vy!=0f
    val pressed get() = since!=0L
    override fun setAlpha(alpha:Int) { paint.alpha=alpha }
    override fun setColorFilter(filter:android.graphics.ColorFilter?) { paint.colorFilter=filter }
    @Deprecated("Required by Drawable")
    override fun getOpacity()=android.graphics.PixelFormat.TRANSLUCENT
    override fun draw(canvas:android.graphics.Canvas) {
        val x=bounds.exactCenterX()
        val y=bounds.exactCenterY()
        val r=window.height*0.022f
        paint.style=android.graphics.Paint.Style.STROKE
        paint.strokeWidth=r*.36f
        paint.color=0xff22180c.toInt()
        canvas.drawCircle(x,y,r,paint)
        paint.strokeWidth=r*.21f
        paint.color=if(pressed) 0xffff8239.toInt() else 0xffffdb83.toInt()
        canvas.drawCircle(x,y,r,paint)
        paint.style=android.graphics.Paint.Style.FILL
        paint.color=0xff000000.toInt()
        canvas.drawCircle(x,y,r*.31f,paint)
        paint.color=0xffffffff.toInt()
        canvas.drawCircle(x,y,r*.19f,paint)
    }
    private fun emit(action:Int) {
        val event=MotionEvent.obtain(since,clock,action,x,y,0)
        event.source=InputDevice.SOURCE_TOUCHSCREEN
        try { host.pointerTouch(event) } finally { event.recycle() }
    }
    fun clear() {
        if(pressed) emit(MotionEvent.ACTION_CANCEL)
        since=0;releaseAt=0;vx=0f;vy=0f
        if(panel.isShowing) panel.dismiss()
        opened=false
        if(running) window.removeCallbacks(this)
        running=false
    }
    fun real(action:Int) {
        if(action==MotionEvent.ACTION_DOWN) { clear();touch=true }
        if(action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_CANCEL) touch=false
    }
    fun lost() { clear();touch=false }
    private fun schedule() {
        if(!running) { running=true;window.postOnAnimation(this) }
    }
    fun direction(dx:Float,dy:Float,context:Int) {
        if(touch || window.width<=0 || window.height<=0) return
        if(mode!=context) { clear(); mode=context }
        vx=dx;vy=dy
        if(vx==0f && vy==0f) return
        if(!opened) {
            if(x==0f && y==0f) {x=window.width*.5f;y=window.height*.5f}
            place()
            opened=true
            last=clock
        }
        visibleUntil=clock+6000
        invalidateSelf()
        schedule()
    }
    fun click(down:Boolean,context:Int) {
        if(touch || !opened || mode!=context) return
        if(down) {
            if(pressed) return
            since=clock;releaseAt=0
            emit(MotionEvent.ACTION_DOWN)
        } else if(pressed) {
            releaseAt=maxOf(clock,since+90)
        }
        visibleUntil=clock+6000
        invalidateSelf()
        schedule()
    }
    override fun run() {
        running=false
        if(!host.hasWindowFocus() || mode!=IrePad.screen || !opened) {clear();return}
        val now=clock
        val dt=(now-last).coerceIn(0,45)*0.001f
        last=now
        if(vx!=0f || vy!=0f) {
            val speed=window.height*1.58f
            x=(x+vx*speed*dt).coerceIn(1f,maxOf(1f,window.width-1f))
            y=(y+vy*speed*dt).coerceIn(1f,maxOf(1f,window.height-1f))
            place()
            if(pressed && releaseAt==0L) emit(MotionEvent.ACTION_MOVE)
            visibleUntil=now+6000
            invalidateSelf()
        }
        if(pressed && releaseAt>0L && now>=releaseAt) {
            emit(MotionEvent.ACTION_UP)
            since=0;releaseAt=0
            invalidateSelf()
        }
        if(!pressed && now>visibleUntil) {clear();return}
        schedule()
    }
}

// Input is written on the Android UI thread and sampled once per Unity frame.
// context changes only when the active screen, section or popup changes.
object IrePad : InputManager.InputDeviceListener {
    private const val TITLE=1
    private const val BROWSE=2
    private const val DIALOG=3
    private const val BATTLE=4
    private const val PAUSE=5
    private const val POTION=128
    private var device = -1
    private var held = 0
    private var edges = 0
    private var axes = 0
    private var lastDown = 0L
    private var reset = false
    private var cursor:MenuPointer?=null
    private var click=false
    private var digital=0
    private var centered=true
    @Volatile var screen=-1
        private set
    private val mode get()=screen and 15

    @Synchronized fun attach(host:OfflineActivity) { cursor=MenuPointer(host);clear() }
    @Synchronized fun detach() { clear();cursor=null }
    @Synchronized fun real(action:Int) { cursor?.real(action) }
    private fun flush() {
        held=0;edges=0;axes=0;digital=0;click=false;reset=true
    }
    @Synchronized fun clear() {
        device=-1
        cursor?.lost()
        flush()
        centered=true
    }
    @JvmStatic @Synchronized fun context(value:Int) {
        if(screen==value) return
        // An old button release must never accept a newly opened prompt.
        if(axes!=0 || cursor?.moving==true) centered=false
        flush()
        screen=value
    }
    override fun onInputDeviceAdded(id:Int) {}
    @Synchronized override fun onInputDeviceChanged(id:Int) { if(id==device) clear() }
    override fun onInputDeviceRemoved(id:Int) = onInputDeviceChanged(id)
    private fun select(id:Int) {
        if(device!=id) {clear();device=id}
    }
    private fun edge(bit:Int) {
        val now=android.os.SystemClock.uptimeMillis()
        if(now-lastDown>300) edges=0
        lastDown=now
        edges=edges or bit
    }
    private fun button(bit:Int,down:Boolean) {
        if(!down) {
            if(held and bit!=0 && mode!=BATTLE && mode!=TITLE) edge(bit)
            held=held and bit.inv()
        } else if(held and bit==0) {
            held=held or bit
            if(mode==BATTLE || mode==TITLE) edge(bit)
        }
    }
    private fun gameSource(e:KeyEvent):Boolean {
        if(e.isFromSource(InputDevice.SOURCE_GAMEPAD) || e.isFromSource(InputDevice.SOURCE_JOYSTICK)) return true
        val d=e.device ?: return false
        return d.supportsSource(InputDevice.SOURCE_GAMEPAD) || d.supportsSource(InputDevice.SOURCE_JOYSTICK)
    }
    @Synchronized fun key(e:KeyEvent):Boolean {
        if(!gameSource(e)) return false
        val arrow=when(e.keyCode){
            KeyEvent.KEYCODE_DPAD_LEFT -> 1
            KeyEvent.KEYCODE_DPAD_RIGHT -> 2
            KeyEvent.KEYCODE_DPAD_UP -> 4
            KeyEvent.KEYCODE_DPAD_DOWN -> 8
            else -> 0
        }
        val bit=when(e.keyCode){
            KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_DPAD_CENTER -> 1
            KeyEvent.KEYCODE_BUTTON_B -> 2
            KeyEvent.KEYCODE_BUTTON_X -> 4
            KeyEvent.KEYCODE_BUTTON_Y -> 8
            KeyEvent.KEYCODE_BUTTON_L1 -> 16
            KeyEvent.KEYCODE_BUTTON_R1 -> 32
            KeyEvent.KEYCODE_BUTTON_START -> 64
            KeyEvent.KEYCODE_DPAD_UP -> POTION
            KeyEvent.KEYCODE_BUTTON_THUMBR -> 256
            else -> if(arrow!=0) 0 else return false
        }
        if(e.repeatCount!=0) return true
        val down=e.action==KeyEvent.ACTION_DOWN
        if(!down && (e.action!=KeyEvent.ACTION_UP || e.deviceId!=device)) return true
        select(e.deviceId)
        if(e.isCanceled){clear();return true}
        if(arrow!=0 && mode!=BATTLE) {
            digital=if(down) digital or arrow else digital and arrow.inv()
            fun direction(a:Int,b:Int)=((if(digital and b!=0) 1 else 0)-(if(digital and a!=0) 1 else 0))*.33f
            if(mode==BROWSE || mode==PAUSE || mode==DIALOG)
                cursor?.direction(direction(1,2),direction(4,8),screen)
            return true
        }
        if(bit==0) return true
        if(bit==1 && (click || (down && cursor?.visible==true && mode!=TITLE))) {
            click=down
            cursor?.click(down,screen)
            return true
        }
        if(down && (bit==2 || bit==64 || mode==BATTLE)) cursor?.clear()
        button(bit,down)
        return true
    }
    private fun axis(v:Float) = ((v.coerceIn(-1f,1f)*127f).toInt() and 255)
    private fun velocity(v:Float):Float {
        val a=((kotlin.math.abs(v)-.19f)/.81f).coerceIn(0f,1f)
        return kotlin.math.sign(v)*a*(.27f+.73f*a)
    }
    @Synchronized fun move(e:MotionEvent):Boolean {
        if(!e.isFromSource(InputDevice.SOURCE_JOYSTICK) || e.actionMasked!=MotionEvent.ACTION_MOVE) return false
        select(e.deviceId)
        val x=e.getAxisValue(MotionEvent.AXIS_X)
        val y=e.getAxisValue(MotionEvent.AXIS_Y)
        val a=e.getAxisValue(MotionEvent.AXIS_Z)
        val b=e.getAxisValue(MotionEvent.AXIS_RZ)
        val hx=e.getAxisValue(MotionEvent.AXIS_HAT_X)
        val hy=e.getAxisValue(MotionEvent.AXIS_HAT_Y)
        val moving=x*x+y*y>.18f*.18f
        if(!centered) {
            if(mode==BATTLE && moving) return true
            centered=true
        }
        if(mode==BATTLE) {
            axes=if(moving) (axis(x) shl 12) or (axis(-y) shl 20) else 0
            if(moving) cursor?.clear()
            else cursor?.direction(velocity(a),velocity(b),screen)
            for(i in 0 until e.historySize) button(POTION,e.getHistoricalAxisValue(MotionEvent.AXIS_HAT_Y,i)<-.5f)
            button(POTION,hy<-.5f)
        } else if(mode==BROWSE || mode==DIALOG || mode==PAUSE) {
            if(hx!=0f || hy!=0f) cursor?.direction(.33f*hx,.33f*hy,screen)
            else if(moving) cursor?.direction(velocity(x),velocity(y),screen)
            else cursor?.direction(velocity(a)*.38f,velocity(b)*.38f,screen)
        }
        return true
    }
    @JvmStatic @Synchronized fun read():Int {
        val pressed=if(android.os.SystemClock.uptimeMillis()-lastDown<=300) edges else 0
        val input=pressed or axes or
            (if(device!=-1) (1 shl 28) else 0) or
            (if(held and 16!=0) 512 else 0) or
            (if(held and 256!=0) 1024 else 0) or
            (if(reset) 2048 else 0)
        reset=false
        edges=0
        return input
    }
}
