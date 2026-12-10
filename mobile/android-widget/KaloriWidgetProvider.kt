package com.kaloritakip.app.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews
import com.kaloritakip.app.MainActivity
import com.kaloritakip.app.R
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors

/**
 * Kalori Takip — Yerel Android Ana Ekran & Kilit Ekranı Widget'ı.
 *
 * Backend `/api/widget/summary?wt=<token>` ucundan canlı kalan kalori,
 * kalan protein ve bekleyen takviyeleri çekip widget üzerinde gösterir.
 */
class KaloriWidgetProvider : AppWidgetProvider() {

    companion object {
        const val ACTION_REFRESH = "com.kaloritakip.app.widget.ACTION_REFRESH"
        const val PREFS_NAME = "kalori_takip_widget_prefs"
        const val KEY_SUMMARY_URL = "widget_summary_url"

        // İlk kurulumda Ayarlar -> Canlı Widget Merkezi'nden kopyalanan URL buraya yazılabilir
        // veya SharedPreferences üzerinden dinamik kaydedilebilir.
        private const val DEFAULT_SUMMARY_URL = ""

        private val executor = Executors.newSingleThreadExecutor()

        fun saveSummaryUrl(context: Context, summaryUrl: String) {
            context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_SUMMARY_URL, summaryUrl.trim())
                .apply()
        }

        fun triggerRefresh(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, KaloriWidgetProvider::class.java))
            if (ids.isNotEmpty()) {
                val intent = Intent(context, KaloriWidgetProvider::class.java).apply {
                    action = AppWidgetManager.ACTION_APPWIDGET_UPDATE
                    putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, ids)
                }
                context.sendBroadcast(intent)
            }
        }
    }

    override fun onUpdate(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetIds: IntArray
    ) {
        for (widgetId in appWidgetIds) {
            updateSingleWidget(context, appWidgetManager, widgetId)
        }
    }

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)
        if (intent.action == ACTION_REFRESH) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, KaloriWidgetProvider::class.java))
            onUpdate(context, manager, ids)
        }
    }

    private fun updateSingleWidget(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetId: Int
    ) {
        val views = RemoteViews(context.packageName, R.layout.widget_kalori)
        bindIntents(context, views)

        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val summaryUrl = prefs.getString(KEY_SUMMARY_URL, DEFAULT_SUMMARY_URL).orEmpty().trim()

        if (summaryUrl.isEmpty()) {
            views.setTextViewText(R.id.tv_kalori_left, "Widget URL Ayarlanmadı")
            views.setTextViewText(R.id.tv_protein_left, "Ayarlar → Widget Merkezi")
            views.setTextViewText(R.id.tv_supplements, "Canlı JSON URL'sini ekleyin")
            views.setTextViewText(R.id.tv_updated_at, "--:--")
            appWidgetManager.updateAppWidget(appWidgetId, views)
            return
        }

        executor.execute {
            try {
                val json = fetchSummaryJson(summaryUrl)
                val calLeft = json.optDouble("calories_left", 0.0).toInt()
                val proLeft = json.optDouble("protein_left", 0.0).toInt()
                val pendingArr = json.optJSONArray("supplements_pending")
                val pendingList = mutableListOf<String>()
                if (pendingArr != null) {
                    for (i in 0 until pendingArr.length()) {
                        val item = pendingArr.optString(i).trim()
                        if (item.isNotEmpty()) pendingList.add(item)
                    }
                }

                val suppText = if (pendingList.isEmpty()) {
                    "Takviyeler: Tamam ✓"
                } else {
                    "Bekleyen: " + pendingList.take(3).joinToString(", ")
                }
                val timeStr = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date())

                val updatedViews = RemoteViews(context.packageName, R.layout.widget_kalori)
                bindIntents(context, updatedViews)
                updatedViews.setTextViewText(R.id.tv_kalori_left, "Kalan: $calLeft kcal")
                updatedViews.setTextViewText(R.id.tv_protein_left, "Protein: ${proLeft}g")
                updatedViews.setTextViewText(R.id.tv_supplements, suppText)
                updatedViews.setTextViewText(R.id.tv_updated_at, timeStr)
                appWidgetManager.updateAppWidget(appWidgetId, updatedViews)
            } catch (_: Exception) {
                val errViews = RemoteViews(context.packageName, R.layout.widget_kalori)
                bindIntents(context, errViews)
                errViews.setTextViewText(R.id.tv_supplements, "Bağlantı bekleniyor (yenilemek için dokun)")
                appWidgetManager.updateAppWidget(appWidgetId, errViews)
            }
        }
    }

    private fun bindIntents(context: Context, views: RemoteViews) {
        val openAppIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            context,
            0,
            openAppIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        views.setOnClickPendingIntent(R.id.widget_root, openPending)

        val refreshIntent = Intent(context, KaloriWidgetProvider::class.java).apply {
            action = ACTION_REFRESH
        }
        val refreshPending = PendingIntent.getBroadcast(
            context,
            1,
            refreshIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        views.setOnClickPendingIntent(R.id.tv_updated_at, refreshPending)
    }

    private fun fetchSummaryJson(urlStr: String): JSONObject {
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 8000
            readTimeout = 8000
            setRequestProperty("Accept", "application/json")
        }
        return try {
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("HTTP $code")
            }
            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            JSONObject(body)
        } finally {
            conn.disconnect()
        }
    }
}
