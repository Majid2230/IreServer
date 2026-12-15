package dev.armbat

import android.content.Context
import android.os.Environment
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.Proxy
import java.net.URL
import java.net.URLConnection
import java.security.MessageDigest
import local.ire.IreApp

@Suppress("UNUSED_PARAMETER")
object ArmbatLog {
    private const val OFF = 5
    private external fun nativeSetLevel(level: Int)
    fun init(context: Context) {
        System.loadLibrary("armbat_jni")
        nativeSetLevel(OFF)
    }
    fun e(tag:String, message:String, error: Throwable?=null) {}
    fun w(tag:String, message:String, error: Throwable?=null) {}
    fun i(tag:String, message:String) {}
    fun flush() {}
}

@Suppress("UNUSED_PARAMETER")
internal object GuestScreen {
    enum class Resolution { P720, P1080, P1440, P2160, NATIVE }
    const val AUTO_RATE = 0
    fun resolution(host: Context, game:String) = Resolution.P720
    fun refreshRate(host: Context, game:String) = 60
    fun widescreen(host: Context) = true
    fun panelSize(host: Context): Pair<Int,Int> = host.resources.displayMetrics.run {
        minOf(widthPixels,heightPixels) to maxOf(widthPixels,heightPixels)
    }
}

object PrivateGameIO {
    @JvmStatic fun getExternalStorageDirectory(): File = GuestStorage.root()
    @JvmStatic fun getExternalStorageState(): String = Environment.MEDIA_MOUNTED
    @JvmStatic fun openConnection(url: URL): URLConnection {
        val base = IreApp.baseURL()
        if (url.protocol == "http" && url.host == "127.0.0.1" && url.port == 18749 &&
            base.isNotEmpty() && url.toExternalForm().startsWith(base + "/")) {
            return (url.openConnection(Proxy.NO_PROXY) as HttpURLConnection).apply {
                instanceFollowRedirects = false
            }
        }
        if (url.protocol == "file" && url.host.isNullOrEmpty()) {
            val file = File(url.toURI()).canonicalFile
            val root = GuestStorage.root().canonicalFile
            if (file.toPath().startsWith(root.toPath()) || file == GuestStorage.game().canonicalFile)
                return url.openConnection()
        }
        if (url.protocol == "jar" && url.file.startsWith("file:")) {
            val archive = URL(url.file.substringBefore("!/"))
            if (archive.host.isNullOrEmpty() && File(archive.toURI()).canonicalFile == GuestStorage.game().canonicalFile)
                return url.openConnection()
        }
        throw IOException("This edition only loads the installed game and offline service.")
    }
}

internal object GuestDex {
    fun prepare(host:Context, apkPath:String, packageName:String, data:File, obb:File, stage: (LaunchStage)->Unit): List<File> {
        require(apkPath == GuestStorage.game().absolutePath && packageName == GuestStorage.PACKAGE)
        require(data == GuestStorage.dataDir(packageName) && obb == GuestStorage.obbDir(packageName))
        stage(LaunchStage.DEX)
        val dir = File(host.codeCacheDir, "ire-runtime")
        check(dir.isDirectory || dir.mkdirs())
        fun stageAsset(name:String, expected:String): File {
            val bytes = host.assets.open(name).use { it.readBytes() }
            val hash = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
            check(hash == expected)
            val dest = File(dir,name)
            if (dest.isFile && !dest.canWrite() && dest.length() == bytes.size.toLong() &&
                dest.readBytes().contentEquals(bytes)) return dest
            val temp = File.createTempFile("ire-", ".part", dir)
            try {
                FileOutputStream(temp).use {
                    check(temp.setReadOnly())
                    it.write(bytes)
                    it.fd.sync()
                }
                android.system.Os.rename(temp.absolutePath,dest.absolutePath)
            } finally { temp.delete() }
            return dest
        }
        return listOf(stageAsset("ire-unity.dex",UNITY_SHA), stageAsset("guestplatform.dex", PLATFORM_SHA))
    }
}
