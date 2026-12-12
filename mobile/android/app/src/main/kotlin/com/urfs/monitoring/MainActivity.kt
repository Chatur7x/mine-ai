package com.urfs.monitoring

import android.media.Ringtone
import android.media.RingtoneManager
import android.os.Bundle
import android.view.WindowManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var ringtone: Ringtone? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Status-alert dialogs must be able to appear over the lock screen
        // and turn the screen on when a warning/critical alert fires.
        window.addFlags(
            WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
        )
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "urfs/alert")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "playAlert" -> {
                        playAlertSound()
                        result.success(null)
                    }
                    "stopAlert" -> {
                        stopAlertSound()
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }
    }

    private fun playAlertSound() {
        stopAlertSound()
        // Use the phone's default ringtone (not the alarm sound), looping
        // until the alert is dismissed. Fall back to the notification
        // sound if no ringtone is configured.
        val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        ringtone = RingtoneManager.getRingtone(applicationContext, uri)?.apply {
            isLooping = true
            play()
        }
    }

    private fun stopAlertSound() {
        ringtone?.stop()
        ringtone = null
    }
}
