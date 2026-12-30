package id.nexcloud.android

import android.content.ContentUris
import android.content.Context
import android.net.Uri
import android.provider.MediaStore
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit
import org.json.JSONArray
import org.json.JSONObject

private const val BACKUP_API = "https://nexcloud-cloud.akmaludienramadhan1.workers.dev"
private const val BACKUP_WORK = "nexcloud-photo-backup"

fun schedulePhotoBackup(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.UNMETERED)
        .setRequiresCharging(true)
        .build()
    val request = PeriodicWorkRequestBuilder<PhotoBackupWorker>(6, TimeUnit.HOURS)
        .setConstraints(constraints)
        .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.MINUTES)
        .build()
    WorkManager.getInstance(context).enqueueUniquePeriodicWork(
        BACKUP_WORK, ExistingPeriodicWorkPolicy.UPDATE, request
    )
}

fun cancelPhotoBackup(context: Context) {
    WorkManager.getInstance(context).cancelUniqueWork(BACKUP_WORK)
}

class PhotoBackupWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("nexcloud", Context.MODE_PRIVATE)
        if (!prefs.getBoolean("backup_enabled", false)) return Result.success()
        val token = prefs.getString("token", "") ?: ""
        if (token.isEmpty()) return Result.success()
        return try {
            val done = backupNewPhotos(applicationContext, token)
            prefs.edit()
                .putString("backup_last", "${System.currentTimeMillis()}|$done")
                .apply()
            Result.success()
        } catch (e: Exception) {
            Result.retry()
        }
    }
}

/** Uploads photos not yet backed up. Returns how many were uploaded. */
suspend fun backupNewPhotos(context: Context, token: String): Int {
    val prefs = context.getSharedPreferences("nexcloud", Context.MODE_PRIVATE)
    val backed = prefs.getStringSet("backed_photos", emptySet())?.toMutableSet()
        ?: mutableSetOf()
    val collection = MediaStore.Images.Media.EXTERNAL_CONTENT_URI
    val projection = arrayOf(
        MediaStore.Images.Media._ID,
        MediaStore.Images.Media.DISPLAY_NAME,
        MediaStore.Images.Media.SIZE,
        MediaStore.Images.Media.DATE_MODIFIED
    )
    // Only photos taken after backup was first enabled, so turning it on
    // does not flood the 9.5 GB B2 quota with the whole gallery.
    val sinceSeconds = prefs.getLong("backup_since", 0L) / 1000
    var uploaded = 0
    context.contentResolver.query(
        collection, projection, null, null,
        "${MediaStore.Images.Media.DATE_MODIFIED} ASC"
    )?.use { cursor ->
        val idIdx = cursor.getColumnIndexOrThrow(MediaStore.Images.Media._ID)
        val nameIdx = cursor.getColumnIndexOrThrow(MediaStore.Images.Media.DISPLAY_NAME)
        val sizeIdx = cursor.getColumnIndexOrThrow(MediaStore.Images.Media.SIZE)
        val modIdx = cursor.getColumnIndexOrThrow(MediaStore.Images.Media.DATE_MODIFIED)
        while (cursor.moveToNext()) {
            val id = cursor.getLong(idIdx)
            val modified = cursor.getLong(modIdx)
            val key = "$id:$modified"
            if (key in backed) continue
            if (sinceSeconds > 0 && modified < sinceSeconds) continue
            val name = cursor.getString(nameIdx) ?: "foto-$id.jpg"
            val size = cursor.getLong(sizeIdx)
            if (size <= 0) continue
            val uri = ContentUris.withAppendedId(collection, id)
            uploadPhoto(context, token, uri, name, size)
            backed.add(key)
            uploaded++
            prefs.edit().putStringSet("backed_photos", backed).apply()
            if (uploaded >= 50) break
        }
    }
    return uploaded
}

private suspend fun uploadPhoto(
    context: Context,
    token: String,
    uri: Uri,
    name: String,
    size: Long
) {
    val up = backupHttpJson(
        "/uploads", "POST", token,
        JSONObject().put("name", name).put("size", size).put("folder", "/Backup Foto")
    )
    val uploadId = up.getString("upload_id")
    try {
        when (up.getString("mode")) {
            "single" -> {
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw Exception("foto tidak bisa dibuka: $name")
                input.use { backupPut(up.getString("put_url"), it, size) }
                backupHttpJson("/uploads/$uploadId/complete", "POST", token, JSONObject())
            }
            "drive-resumable" -> {
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw Exception("foto tidak bisa dibuka: $name")
                val text = input.use { backupPut(up.getString("session_url"), it, size).second }
                val driveId = JSONObject(text).optString("id")
                if (driveId.isBlank()) throw Exception("respons Drive tanpa id file")
                backupHttpJson(
                    "/uploads/$uploadId/complete", "POST", token,
                    JSONObject().put("drive_file_id", driveId)
                )
            }
            else -> {
                val partSize = up.getLong("part_size")
                val partCount = up.getInt("part_count")
                val parts = JSONArray()
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw Exception("foto tidak bisa dibuka: $name")
                input.use { stream ->
                    for (i in 1..partCount) {
                        val remaining = size - (i - 1) * partSize
                        val length = minOf(partSize, remaining)
                        val chunk = stream.readNBytes(length.toInt())
                        val part = backupHttpJson(
                            "/uploads/$uploadId/parts/$i", "POST", token, JSONObject()
                        )
                        val (etag, _) = backupPut(
                            part.getString("put_url"),
                            chunk.inputStream(),
                            chunk.size.toLong()
                        )
                        parts.put(JSONObject().put("part_number", i).put("etag", etag))
                    }
                }
                backupHttpJson(
                    "/uploads/$uploadId/complete", "POST", token,
                    JSONObject().put("parts", parts)
                )
            }
        }
    } catch (e: Exception) {
        runCatching { backupHttpJson("/uploads/$uploadId", "DELETE", token, null) }
        throw e
    }
}

private fun backupHttpJson(
    path: String,
    method: String,
    token: String,
    body: JSONObject?
): JSONObject {
    val conn = URL(BACKUP_API + path).openConnection() as HttpURLConnection
    conn.requestMethod = method
    conn.setRequestProperty("content-type", "application/json")
    conn.setRequestProperty("authorization", "Bearer $token")
    if (body != null) {
        conn.doOutput = true
        conn.outputStream.use { it.write(body.toString().toByteArray()) }
    }
    val stream = if (conn.responseCode in 200..299) conn.inputStream else conn.errorStream
    val text = stream?.bufferedReader()?.readText() ?: "{}"
    val json = JSONObject(text)
    if (conn.responseCode !in 200..299) {
        throw Exception(json.optString("error", "HTTP ${conn.responseCode}"))
    }
    return json
}

private fun backupPut(url: String, input: InputStream, length: Long): Pair<String?, String> {
    val conn = URL(url).openConnection() as HttpURLConnection
    conn.requestMethod = "PUT"
    conn.doOutput = true
    conn.setFixedLengthStreamingMode(length)
    conn.outputStream.use { out -> input.copyTo(out, 64 * 1024) }
    val code = conn.responseCode
    val text = runCatching {
        (if (code in 200..299) conn.inputStream else conn.errorStream)
            ?.bufferedReader()?.readText() ?: ""
    }.getOrDefault("")
    if (code !in 200..299) throw Exception("PUT gagal: HTTP $code")
    return conn.getHeaderField("ETag") to text
}

@Composable
fun BackupCard(
    enabled: Boolean,
    status: String,
    busy: Boolean,
    onToggle: () -> Unit,
    onRunNow: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .background(Color(0xFF140C07).copy(alpha = 0.75f))
            .border(1.dp, Color(0xFFF3DFBA).copy(alpha = 0.35f), RoundedCornerShape(8.dp))
            .padding(12.dp)
    ) {
        Text(
            "Backup foto otomatis",
            color = Color(0xFFF3DFBA), fontSize = 15.sp, fontWeight = FontWeight.Bold
        )
        Spacer(Modifier.height(4.dp))
        Text(
            if (enabled) {
                "Aktif. Foto baru naik ke rak B2 saat Wi-Fi dan charging. $status"
            } else {
                "Mati. Nyalakan supaya foto baru naik sendiri ke rak B2 saat Wi-Fi dan charging."
            },
            color = Color(0xFFF3DFBA), fontSize = 12.sp
        )
        Spacer(Modifier.height(10.dp))
        Row {
            Text(
                when {
                    busy -> "Bekerja..."
                    enabled -> "Matikan"
                    else -> "Nyalakan"
                },
                color = Color(0xFF33220F), fontSize = 13.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(Color(0xFFE8956D))
                    .clickableNoRipple { if (!busy) onToggle() }
                    .padding(horizontal = 14.dp, vertical = 8.dp)
            )
            if (enabled && !busy) {
                Spacer(Modifier.padding(horizontal = 6.dp))
                Text(
                    "Backup sekarang",
                    color = Color(0xFFF3DFBA), fontSize = 13.sp,
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .border(1.dp, Color(0xFFF3DFBA).copy(alpha = 0.5f), RoundedCornerShape(6.dp))
                        .clickableNoRipple { onRunNow() }
                        .padding(horizontal = 14.dp, vertical = 8.dp)
                )
            }
        }
    }
}

@Composable
private fun Modifier.clickableNoRipple(onClick: () -> Unit): Modifier {
    val interaction = androidx.compose.runtime.remember { MutableInteractionSource() }
    return this.clickable(
        interactionSource = interaction,
        indication = null,
        onClick = onClick
    )
}
