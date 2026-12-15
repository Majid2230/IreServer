package dev.armbat

import java.io.File
import android.content.Context

enum class LaunchStage { PREPARE, DEX, DEX_READ, DEX_REWRITE, DEX_WRITE, NATIVE, RESOURCES, SURFACE, ACTIVITY, READY }

internal object GuestStorage {
    const val PACKAGE = "local.ire.slop.game"
    const val ACTIVITY = "com.unity3d.player.UnityPlayerActivity"
    private lateinit var base: File
    fun init(context: Context) {
        base = context.filesDir
        ensure(PACKAGE)
    }
    fun root(): File = File(base,"unity")
    fun game(): File = File(base,"ire-game.apk")
    fun isAvailable(): Boolean = root().isDirectory
    fun dataDir(packageName:String):File {
        require(packageName == PACKAGE)
        return File(root(),"android/data/$PACKAGE")
    }
    fun externalFilesDir(packageName:String) = File(dataDir(packageName),"files")
    fun externalCacheDir(packageName:String) = File(dataDir(packageName),"cache")
    fun obbDir(packageName:String):File {
        require(packageName == PACKAGE)
        return File(root(),"android/obb/$PACKAGE")
    }
    fun ensure(packageName: String) {
        for (name in listOf("files", "cache", "databases", "shared_prefs")) {
            val folder = File(dataDir(packageName),name)
            require(folder.isDirectory || folder.mkdirs())
        }
        val obb = obbDir(packageName)
        require(obb.isDirectory || obb.mkdirs())
    }
}
