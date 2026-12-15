package dev.armbat

import android.app.Activity
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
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
        hideBars()
        guest.resume()
        begin()
    }

    override fun onPause() {
        active = false
        guest.pause()
        super.onPause()
    }

    override fun onWindowFocusChanged(focused: Boolean) {
        super.onWindowFocusChanged(focused)
        if (focused) hideBars()
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        guest.onConfigurationChanged(newConfig)
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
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
