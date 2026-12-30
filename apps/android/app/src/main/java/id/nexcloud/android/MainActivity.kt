package id.nexcloud.android

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private const val API = "https://nexcloud-cloud.akmaludienramadhan1.workers.dev"

// Token warna DESIGN-SYSTEM.md
private object NC {
    val RoomDeep = Color(0xFF1D130C)
    val Room = Color(0xFF241811)
    val RoomSoft = Color(0xFF332416)
    val WoodDark = Color(0xFF6E4825)
    val Wood = Color(0xFF9A6A3D)
    val WoodLight = Color(0xFFC79A5E)
    val Paper = Color(0xFFF3DFBA)
    val Label = Color(0xFFFFF6DF)
    val Accent = Color(0xFFE8956D)
    val Window = Color(0xFFF4F7F5)
    val WindowHead = Color(0xFFDFE9E5)
    val Ink = Color(0xFF17302C)
    val Ok = Color(0xFFBFE3C8)
    val Off = Color(0xFFE0A49A)
    val Karton = Color(0xFFD8B07C)
    val KartonDark = Color(0xFFBD9257)
    val CapGreen = Color(0xFF3F6B3A)
    val CapRed = Color(0xFFA03D2A)
    val DarkText = Color(0xFF33220F)
}

data class CloudFile(val id: String, val name: String, val size: Long, val provider: String)

data class Provider(
    val id: String,
    val label: String?,
    val email: String?,
    val quotaBytes: Long,
    val usedBytes: Long,
    val connected: Boolean
)

private fun kindOf(id: String): String = when {
    id == "b2" -> "b2"
    id == "drive" || id.startsWith("drive:") -> "drive"
    else -> "lain"
}

private fun providerName(p: Provider): String {
    if (!p.label.isNullOrBlank()) return p.label
    return when (kindOf(p.id)) {
        "b2" -> "Rak B2"
        "drive" -> if (!p.email.isNullOrBlank()) "Rak Drive ${p.email}" else "Rak Drive"
        else -> "Rak ${p.id}"
    }
}

private fun fileOnShelf(file: CloudFile, p: Provider): Boolean = file.provider == kindOf(p.id)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                Surface(modifier = Modifier.fillMaxSize(), color = NC.Room) {
                    NexCloudApp()
                }
            }
        }
    }
}

private fun fmtSize(bytes: Long): String = when {
    bytes < 0 -> "-"
    bytes < 1024 -> "$bytes B"
    bytes < 1024L * 1024 -> "%.1f KB".format(bytes / 1024.0)
    bytes < 1024L * 1024 * 1024 -> "%.1f MB".format(bytes / 1048576.0)
    else -> "%.2f GB".format(bytes / 1073741824.0)
}

private suspend fun httpJson(
    path: String,
    method: String = "GET",
    token: String = "",
    body: JSONObject? = null
): JSONObject = withContext(Dispatchers.IO) {
    val conn = URL(API + path).openConnection() as HttpURLConnection
    conn.requestMethod = method
    conn.setRequestProperty("content-type", "application/json")
    if (token.isNotEmpty()) conn.setRequestProperty("authorization", "Bearer $token")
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
    json
}

/** PUT stream, kembalikan ETag dan isi respons (respons Google Drive berisi id file). */
private suspend fun putStream(url: String, input: InputStream, length: Long): Pair<String?, String> =
    withContext(Dispatchers.IO) {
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
        if (code !in 200..299) {
            throw Exception("PUT gagal: HTTP $code")
        }
        conn.getHeaderField("ETag") to text
    }

// ---------- Logo Rak-N V1 ----------
@Composable
fun LogoRakN(size: Int = 44) {
    Box(modifier = Modifier.size(size.dp)) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val w = this.size.width
            val h = this.size.height
            fun x(v: Float) = w * v / 220f
            fun y(v: Float) = h * v / 220f
            drawRoundRect(NC.Room, cornerRadius = CornerRadius(x(30f), y(30f)))
            drawCircle(NC.Accent.copy(alpha = 0.16f), radius = x(78f), center = Offset(x(110f), y(104f)))
            // papan atas dan bawah
            drawRoundRect(NC.Wood, Offset(x(34f), y(34f)), Size(x(152f), y(15f)), CornerRadius(x(4f), y(4f)))
            drawRoundRect(NC.Wood, Offset(x(34f), y(171f)), Size(x(152f), y(15f)), CornerRadius(x(4f), y(4f)))
            // dua tiang
            drawRect(NC.Paper, Offset(x(48f), y(49f)), Size(x(22f), y(122f)))
            drawRect(NC.Paper, Offset(x(150f), y(49f)), Size(x(22f), y(122f)))
            // diagonal oranye
            val diag = Path().apply {
                moveTo(x(70f), y(83f)); lineTo(x(150f), y(187f))
                lineTo(x(150f), y(153f)); lineTo(x(70f), y(49f)); close()
            }
            drawPath(diag, NC.Accent)
            // paku
            listOf(59f to 62f, 161f to 62f, 59f to 158f, 161f to 158f).forEach { (px, py) ->
                drawCircle(Color(0xFF3A2817), radius = x(4f), center = Offset(x(px), y(py)))
            }
            // tali label
            drawLine(NC.Paper, Offset(x(168f), y(49f)), Offset(x(178f), y(76f)), strokeWidth = x(3f))
        }
        // label gantung 01
        Box(
            modifier = Modifier
                .align(Alignment.TopEnd)
                .offset(x = (-size * 0.04f).dp, y = (size * 0.34f).dp)
                .rotate(9f)
                .clip(RoundedCornerShape(3.dp))
                .background(NC.Label)
                .border(1.dp, Color(0xFF3A2817), RoundedCornerShape(3.dp))
                .padding(horizontal = 3.dp, vertical = 1.dp)
        ) {
            Text("01", color = NC.DarkText, fontSize = (size * 0.16f).sp, fontWeight = FontWeight.Black)
        }
    }
}

// ---------- Ikon garis digambar Canvas (tanpa library ikon) ----------
enum class Glyph { RAK, PACK, CARI, TRASH, DOWNLOAD, KELUAR, KUNCI, MUAT }

@Composable
fun GlyphIcon(kind: Glyph, color: Color, size: Int = 20) {
    Canvas(modifier = Modifier.size(size.dp)) {
        val w = this.size.width
        val h = this.size.height
        fun p(x: Float, y: Float) = Offset(w * x / 24f, h * y / 24f)
        val sw = w * 2f / 24f
        fun line(a: Offset, b: Offset) = drawLine(color, a, b, strokeWidth = sw, cap = StrokeCap.Round)
        when (kind) {
            Glyph.RAK -> {
                line(p(4f, 4f), p(4f, 20f)); line(p(20f, 4f), p(20f, 20f))
                line(p(4f, 8f), p(20f, 8f)); line(p(4f, 16f), p(20f, 16f))
                line(p(8f, 8f), p(8f, 16f)); line(p(12f, 8f), p(12f, 16f))
            }
            Glyph.PACK -> {
                val box = Path().apply {
                    moveTo(p(3f, 8f).x, p(3f, 8f).y); lineTo(p(12f, 3f).x, p(12f, 3f).y)
                    lineTo(p(21f, 8f).x, p(21f, 8f).y); lineTo(p(21f, 16f).x, p(21f, 16f).y)
                    lineTo(p(12f, 21f).x, p(12f, 21f).y); lineTo(p(3f, 16f).x, p(3f, 16f).y); close()
                }
                drawPath(box, color, style = Stroke(width = sw))
                line(p(3f, 8f), p(12f, 13f)); line(p(21f, 8f), p(12f, 13f)); line(p(12f, 13f), p(12f, 21f))
            }
            Glyph.CARI -> {
                drawCircle(color, radius = w * 6.5f / 24f, center = p(10.5f, 10.5f), style = Stroke(width = sw * 1.2f))
                line(p(15.5f, 15.5f), p(21f, 21f))
            }
            Glyph.TRASH -> {
                line(p(4f, 7f), p(20f, 7f)); line(p(9f, 7f), p(9f, 4f))
                line(p(9f, 4f), p(15f, 4f)); line(p(15f, 4f), p(15f, 7f))
                line(p(6f, 7f), p(7f, 20f)); line(p(7f, 20f), p(17f, 20f)); line(p(17f, 20f), p(18f, 7f))
                line(p(10f, 11f), p(10f, 17f)); line(p(14f, 11f), p(14f, 17f))
            }
            Glyph.DOWNLOAD -> {
                line(p(12f, 3f), p(12f, 15f)); line(p(6f, 10f), p(12f, 16f))
                line(p(18f, 10f), p(12f, 16f)); line(p(4f, 21f), p(20f, 21f))
            }
            Glyph.KELUAR -> {
                line(p(9f, 4f), p(5f, 4f)); line(p(5f, 4f), p(5f, 20f)); line(p(5f, 20f), p(9f, 20f))
                line(p(10f, 12f), p(20f, 12f)); line(p(16f, 7f), p(21f, 12f)); line(p(16f, 17f), p(21f, 12f))
            }
            Glyph.KUNCI -> {
                drawCircle(color, radius = w * 4.5f / 24f, center = p(8f, 15f), style = Stroke(width = sw))
                line(p(11f, 12f), p(20f, 3f)); line(p(16f, 7f), p(19f, 10f)); line(p(13f, 10f), p(16f, 13f))
            }
            Glyph.MUAT -> {
                drawArc(color, startAngle = -40f, sweepAngle = 300f, useCenter = false,
                    topLeft = p(4f, 4f), size = Size(w * 16f / 24f, h * 16f / 24f), style = Stroke(width = sw))
                line(p(20f, 3f), p(20f, 8f)); line(p(20f, 8f), p(15f, 8f))
            }
        }
    }
}

// ---------- Sistem tombol per zona ----------
@Composable
private fun Nails() {
    Row(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 6.dp),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        repeat(2) {
            Box(
                Modifier.size(7.dp).clip(RoundedCornerShape(50))
                    .background(Brush.radialGradient(listOf(NC.Paper, Color(0xFF5D3D1F))))
                    .border(1.dp, Color(0xFF3A2817), RoundedCornerShape(50))
            )
        }
    }
}

@Composable
fun WoodButton(
    text: String,
    glyph: Glyph,
    active: Boolean = false,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Box(modifier = modifier.alpha(if (enabled) 1f else 0.45f)) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .offset(y = if (active) (-6).dp else 0.dp)
                .clip(RoundedCornerShape(7.dp))
                .background(
                    Brush.verticalGradient(
                        if (active) listOf(Color(0xFFF6DDAE), Color(0xFFD8A866))
                        else listOf(Color(0xFFE8CF9F), NC.WoodLight)
                    )
                )
                .clickable(enabled = enabled) { onClick() }
                .padding(top = 5.dp, bottom = 7.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Nails()
            Spacer(Modifier.height(2.dp))
            GlyphIcon(glyph, NC.DarkText, 22)
            Text(text, color = NC.DarkText, fontSize = 10.sp, fontWeight = FontWeight.Black, letterSpacing = 1.sp)
        }
        if (active) {
            Box(
                modifier = Modifier.align(Alignment.TopEnd).offset(x = 4.dp, y = (-12).dp)
                    .rotate(8f).clip(RoundedCornerShape(4.dp)).background(NC.Accent)
                    .padding(horizontal = 6.dp, vertical = 2.dp)
            ) { Text("01", color = NC.DarkText, fontSize = 9.sp, fontWeight = FontWeight.Black) }
        }
    }
}

@Composable
fun KartonButton(
    text: String,
    glyph: Glyph,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Box(
        modifier = modifier
            .alpha(if (enabled) 1f else 0.5f)
            .clip(RoundedCornerShape(6.dp))
            .background(Brush.verticalGradient(listOf(NC.Karton, NC.KartonDark)))
            .border(2.dp, NC.WoodDark.copy(alpha = 0.45f), RoundedCornerShape(6.dp))
            .clickable(enabled = enabled) { onClick() }
            .padding(vertical = 13.dp),
        contentAlignment = Alignment.Center
    ) {
        // selotip tengah
        Box(
            Modifier.width(16.dp).height(46.dp)
                .background(Color(0xFFFFF0C8).copy(alpha = 0.4f))
        )
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            GlyphIcon(glyph, NC.DarkText, 20)
            Text(text, color = NC.DarkText, fontSize = 15.sp, fontWeight = FontWeight.Black)
        }
    }
}

@Composable
fun PaperButton(
    text: String,
    glyph: Glyph,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Row(
        modifier = modifier
            .alpha(if (enabled) 1f else 0.5f)
            .clip(RoundedCornerShape(4.dp))
            .background(Brush.verticalGradient(listOf(Color(0xFFFFFDF4), NC.Label)))
            .border(1.dp, Color(0xFFD8C49A), RoundedCornerShape(4.dp))
            .clickable(enabled = enabled) { onClick() }
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        GlyphIcon(glyph, Color(0xFF4A3419), 16)
        Text(text, color = Color(0xFF4A3419), fontSize = 13.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
fun CapButton(text: String, glyph: Glyph, color: Color, tilt: Float, onClick: () -> Unit) {
    Row(
        modifier = Modifier
            .rotate(tilt)
            .clip(RoundedCornerShape(4.dp))
            .border(2.dp, color, RoundedCornerShape(4.dp))
            .clickable { onClick() }
            .padding(horizontal = 7.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        GlyphIcon(glyph, color, 14)
        Text(text, color = color, fontSize = 11.sp, fontWeight = FontWeight.Black)
    }
}

@Composable
fun PaperLabel(text: String, fontSize: Int = 11) {
    Box(
        modifier = Modifier.clip(RoundedCornerShape(3.dp)).background(NC.Label)
            .padding(horizontal = 6.dp, vertical = 2.dp)
    ) {
        Text(
            text, color = NC.DarkText, fontSize = fontSize.sp, fontWeight = FontWeight.Bold,
            maxLines = 2, overflow = TextOverflow.Ellipsis
        )
    }
}

// ---------- Aplikasi ----------
@Composable
fun NexCloudApp() {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("nexcloud", Context.MODE_PRIVATE) }
    var token by remember { mutableStateOf(prefs.getString("token", "") ?: "") }
    var password by remember { mutableStateOf("") }
    var providers by remember { mutableStateOf<List<Provider>>(emptyList()) }
    var files by remember { mutableStateOf<List<CloudFile>>(emptyList()) }
    var selectedId by remember { mutableStateOf<String?>(null) }
    var view by remember { mutableStateOf("rak") }
    var query by remember { mutableStateOf("") }
    var sheetOpen by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var backupEnabled by remember {
        mutableStateOf(prefs.getBoolean("backup_enabled", false))
    }
    var backupBusy by remember { mutableStateOf(false) }
    var backupStatus by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(false) }
    var loadError by remember { mutableStateOf<String?>(null) }
    val trashed = remember { mutableStateListOf<CloudFile>() }
    val log = remember { mutableStateListOf<String>() }
    val scope = rememberCoroutineScope()
    val searchFocus = remember { FocusRequester() }

    fun say(message: String) {
        log.add(message)
        while (log.size > 30) log.removeAt(0)
    }

    val selected = providers.firstOrNull { it.id == selectedId } ?: providers.firstOrNull()
    val packDisabled = busy || selected == null || !selected.connected
    val packReason = when {
        selected == null -> "Belum ada rak."
        !selected.connected -> "${providerName(selected)} belum terhubung, packing dinonaktifkan."
        else -> ""
    }

    suspend fun refresh() {
        loading = true
        try {
            val p = httpJson("/providers", token = token)
            val arr = p.getJSONArray("providers")
            providers = (0 until arr.length()).map {
                val o = arr.getJSONObject(it)
                Provider(
                    id = o.getString("id"),
                    label = o.optString("label").ifBlank { null },
                    email = o.optString("email").ifBlank { null },
                    quotaBytes = o.optLong("quota_bytes"),
                    usedBytes = o.optLong("used_bytes"),
                    connected = o.optBoolean("connected")
                )
            }
            if (selectedId == null || providers.none { it.id == selectedId }) {
                selectedId = providers.firstOrNull { it.connected }?.id ?: providers.firstOrNull()?.id
            }
            val farr = httpJson("/files", token = token).getJSONArray("files")
            files = (0 until farr.length()).map {
                val f = farr.getJSONObject(it)
                CloudFile(
                    f.getString("id"), f.getString("name"), f.getLong("size"),
                    f.optString("provider", "b2").ifBlank { "b2" }
                )
            }
            loadError = null
        } catch (e: Exception) {
            loadError = e.message ?: "gagal memuat"
            throw e
        } finally {
            loading = false
        }
    }

    LaunchedEffect(token) {
        if (token.isNotEmpty()) {
            try {
                refresh()
            } catch (e: Exception) {
                say("Error: ${e.message}")
            }
        }
    }

    suspend fun upload(uri: Uri) {
        val shelf = selected ?: throw Exception("belum ada rak terpilih")
        if (!shelf.connected) throw Exception(packReason)
        var name = "file"
        var size = 0L
        context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                val sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE)
                if (nameIdx >= 0) name = cursor.getString(nameIdx)
                if (sizeIdx >= 0) size = cursor.getLong(sizeIdx)
            }
        }
        say("Packing $name (${fmtSize(size)}) ke ${providerName(shelf)}...")
        val body = JSONObject().put("name", name).put("size", size)
        if (kindOf(shelf.id) == "drive") body.put("provider", "drive")
        val up = httpJson("/uploads", "POST", token, body)
        val uploadId = up.getString("upload_id")
        try {
            when (up.getString("mode")) {
                "drive-resumable" -> {
                    val input = context.contentResolver.openInputStream(uri)
                        ?: throw Exception("file tidak bisa dibuka")
                    val (_, text) = input.use { putStream(up.getString("session_url"), it, size) }
                    val driveId = JSONObject(text).optString("id")
                    if (driveId.isBlank()) throw Exception("respons Drive tanpa id file")
                    httpJson(
                        "/uploads/$uploadId/complete", "POST", token,
                        JSONObject().put("drive_file_id", driveId)
                    )
                }
                "single" -> {
                    val input = context.contentResolver.openInputStream(uri)
                        ?: throw Exception("file tidak bisa dibuka")
                    input.use { putStream(up.getString("put_url"), it, size) }
                    httpJson("/uploads/$uploadId/complete", "POST", token, JSONObject())
                }
                else -> {
                    val partSize = up.getLong("part_size")
                    val partCount = up.getInt("part_count")
                    val parts = JSONArray()
                    val input = context.contentResolver.openInputStream(uri)
                        ?: throw Exception("file tidak bisa dibuka")
                    input.use { stream ->
                        for (i in 1..partCount) {
                            val remaining = size - (i - 1) * partSize
                            val length = minOf(partSize, remaining)
                            val chunk = stream.readNBytes(length.toInt())
                            val part = httpJson("/uploads/$uploadId/parts/$i", "POST", token, JSONObject())
                            val (etag, _) = putStream(
                                part.getString("put_url"),
                                chunk.inputStream(),
                                chunk.size.toLong()
                            )
                            parts.put(JSONObject().put("part_number", i).put("etag", etag))
                            say("Bagian $i/$partCount selesai.")
                        }
                    }
                    httpJson(
                        "/uploads/$uploadId/complete", "POST", token,
                        JSONObject().put("parts", parts)
                    )
                }
            }
            say("Packing selesai: $name")
        } catch (e: Exception) {
            runCatching { httpJson("/uploads/$uploadId", "DELETE", token) }
            throw e
        }
    }

    fun runBackupNow() {
        scope.launch {
            backupBusy = true
            try {
                val done = withContext(Dispatchers.IO) { backupNewPhotos(context, token) }
                backupStatus = if (done == 0) {
                    "Tidak ada foto baru."
                } else {
                    "$done foto ter-backup."
                }
                say("Backup foto: $backupStatus")
                refresh()
            } catch (e: Exception) {
                backupStatus = "Gagal: ${e.message}"
                say("Error backup foto: ${e.message}")
            } finally {
                backupBusy = false
            }
        }
    }

    val photoPermission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            val edit = prefs.edit().putBoolean("backup_enabled", true)
            if (prefs.getLong("backup_since", 0L) == 0L) {
                edit.putLong("backup_since", System.currentTimeMillis())
            }
            edit.apply()
            backupEnabled = true
            schedulePhotoBackup(context)
            say("Backup foto otomatis aktif.")
        } else {
            say("Izin foto ditolak, backup tidak aktif.")
        }
    }

    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        if (uris.isEmpty()) return@rememberLauncherForActivityResult
        scope.launch {
            busy = true
            try {
                for (uri in uris) upload(uri)
                refresh()
            } catch (e: Exception) {
                say("Error packing: ${e.message}")
            } finally {
                busy = false
            }
        }
    }

    fun doDownload(file: CloudFile) {
        scope.launch {
            try {
                val d = httpJson("/files/${file.id}/download", token = token)
                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(d.getString("url"))))
            } catch (e: Exception) {
                say("Error: ${e.message}")
            }
        }
    }

    fun doTrash(file: CloudFile) {
        scope.launch {
            try {
                httpJson("/files/${file.id}", "DELETE", token)
                trashed.add(file)
                say("${file.name} dipindah ke trash.")
                refresh()
            } catch (e: Exception) {
                say("Error: ${e.message}")
            }
        }
    }

    Box(
        modifier = Modifier.fillMaxSize()
            .background(Brush.verticalGradient(listOf(NC.RoomSoft, NC.Room, NC.RoomDeep)))
    ) {
        if (token.isEmpty()) {
            LoginScreen(
                password = password,
                onPassword = { password = it },
                busy = busy,
                log = log,
                onLogin = {
                    scope.launch {
                        busy = true
                        try {
                            val login = httpJson(
                                "/auth/login", "POST",
                                body = JSONObject().put("password", password)
                            )
                            val pair = httpJson(
                                "/auth/pair", "POST",
                                body = JSONObject()
                                    .put("code", login.getString("pairing_code"))
                                    .put("device_name", "NexCloud Android")
                                    .put("platform", "android")
                            )
                            val newToken = pair.getString("token")
                            prefs.edit().putString("token", newToken).apply()
                            token = newToken
                            say("Login berhasil, perangkat terdaftar.")
                        } catch (e: Exception) {
                            say("Error: ${e.message}")
                        } finally {
                            busy = false
                        }
                    }
                }
            )
        } else {
            Column(modifier = Modifier.fillMaxSize()) {
                Header(
                    connectedCount = providers.count { it.connected },
                    fileCount = files.size,
                    onLogout = {
                        prefs.edit().remove("token").apply()
                        token = ""
                        providers = emptyList()
                        files = emptyList()
                        trashed.clear()
                    }
                )
                // Rak menumpuk vertikal, ruang bawah untuk sheet + dock
                LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxWidth(),
                    contentPadding = PaddingValues(start = 14.dp, end = 14.dp, top = 6.dp, bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(18.dp)
                ) {
                    if (loading && providers.isEmpty()) {
                        item { PaperLabel("Memuat rak...", 13) }
                    }
                    if (!loading && providers.isEmpty() && loadError == null) {
                        item {
                            Text(
                                "Server belum mengembalikan rak apa pun.",
                                color = NC.Paper, fontSize = 14.sp
                            )
                        }
                    }
                    item {
                        BackupCard(
                            enabled = backupEnabled,
                            status = backupStatus,
                            busy = backupBusy,
                            onToggle = {
                                if (backupEnabled) {
                                    prefs.edit().putBoolean("backup_enabled", false).apply()
                                    backupEnabled = false
                                    cancelPhotoBackup(context)
                                    say("Backup foto otomatis mati.")
                                } else {
                                    photoPermission.launch(
                                        android.Manifest.permission.READ_MEDIA_IMAGES
                                    )
                                }
                            },
                            onRunNow = { runBackupNow() }
                        )
                    }
                    items(providers) { p ->
                        Shelf(
                            provider = p,
                            shelfFiles = files.filter { fileOnShelf(it, p) },
                            selected = selected?.id == p.id && view == "rak",
                            onClick = {
                                selectedId = p.id
                                view = "rak"
                                sheetOpen = true
                            }
                        )
                    }
                    if (log.isNotEmpty()) {
                        item {
                            Box(
                                Modifier.clip(RoundedCornerShape(6.dp))
                                    .background(Color(0xFF140C07).copy(alpha = 0.75f))
                                    .border(1.dp, NC.Paper.copy(alpha = 0.2f), RoundedCornerShape(6.dp))
                                    .padding(10.dp)
                            ) {
                                Text(
                                    log.takeLast(4).joinToString("\n"),
                                    color = NC.Paper, fontSize = 12.sp
                                )
                            }
                        }
                    }
                }

                // Sheet isi rak naik dari bawah
                Sheet(
                    view = view,
                    selected = selected,
                    files = files,
                    trashed = trashed,
                    query = query,
                    onQuery = { query = it },
                    searchFocus = searchFocus,
                    open = sheetOpen,
                    onToggle = { sheetOpen = !sheetOpen },
                    loading = loading,
                    loadError = loadError,
                    busy = busy,
                    packDisabled = packDisabled,
                    packReason = packReason,
                    onPack = { picker.launch(arrayOf("*/*")) },
                    onRetry = {
                        scope.launch {
                            try { refresh() } catch (e: Exception) { say("Error: ${e.message}") }
                        }
                    },
                    onDownload = { doDownload(it) },
                    onTrash = { doTrash(it) }
                )

                // Dock papan nama kayu berpaku
                Row(
                    modifier = Modifier.fillMaxWidth()
                        .background(NC.RoomDeep.copy(alpha = 0.95f))
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    WoodButton("RAK", Glyph.RAK, active = view == "rak", modifier = Modifier.weight(1f)) {
                        view = "rak"; sheetOpen = true
                    }
                    WoodButton("PACK", Glyph.PACK, enabled = !packDisabled, modifier = Modifier.weight(1f)) {
                        picker.launch(arrayOf("*/*"))
                    }
                    WoodButton("CARI", Glyph.CARI, modifier = Modifier.weight(1f)) {
                        view = "rak"; sheetOpen = true
                        scope.launch {
                            kotlinx.coroutines.delay(80)
                            runCatching { searchFocus.requestFocus() }
                        }
                    }
                    WoodButton("TRASH", Glyph.TRASH, active = view == "trash", modifier = Modifier.weight(1f)) {
                        view = "trash"; sheetOpen = true
                    }
                }
            }
        }
    }
}

@Composable
private fun Header(connectedCount: Int, fileCount: Int, onLogout: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth()
            .background(Color(0xFF140C07).copy(alpha = 0.55f))
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        LogoRakN(40)
        Column {
            Text("NexCloud", color = NC.Paper, fontSize = 18.sp, fontWeight = FontWeight.Black)
            Text("gudang pribadimu", color = NC.Karton, fontSize = 11.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.weight(1f))
        Column(horizontalAlignment = Alignment.End) {
            Text("$connectedCount rak terhubung", color = NC.Paper, fontSize = 11.sp)
            Text("$fileCount file di katalog", color = NC.Paper.copy(alpha = 0.75f), fontSize = 11.sp)
        }
        Box(modifier = Modifier.width(76.dp)) {
            WoodButton("Keluar", Glyph.KELUAR, onClick = onLogout)
        }
    }
}

@Composable
private fun LoginScreen(
    password: String,
    onPassword: (String) -> Unit,
    busy: Boolean,
    log: List<String>,
    onLogin: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 24.dp, vertical = 40.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        LogoRakN(110)
        Spacer(Modifier.height(16.dp))
        Text("NexCloud", color = NC.Paper, fontSize = 30.sp, fontWeight = FontWeight.Black)
        Text("gudang pribadimu", color = NC.Karton, fontSize = 14.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(18.dp))
        Text(
            "Cloud pribadi. File tersimpan di rak provider privatmu, tanpa kartu.",
            color = NC.Paper.copy(alpha = 0.85f), fontSize = 14.sp, textAlign = TextAlign.Center
        )
        Spacer(Modifier.height(20.dp))
        OutlinedTextField(
            value = password,
            onValueChange = onPassword,
            label = { Text("Password admin") },
            visualTransformation = PasswordVisualTransformation(),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = NC.Ink,
                unfocusedTextColor = NC.Ink,
                focusedContainerColor = NC.Label,
                unfocusedContainerColor = NC.Label,
                focusedBorderColor = NC.Wood,
                unfocusedBorderColor = Color(0xFFD8C49A),
                focusedLabelColor = NC.WoodDark,
                unfocusedLabelColor = NC.WoodDark,
                cursorColor = NC.WoodDark
            )
        )
        Spacer(Modifier.height(14.dp))
        KartonButton(
            text = if (busy) "Membuka gudang..." else "Login perangkat ini",
            glyph = Glyph.KUNCI,
            enabled = !busy && password.isNotEmpty(),
            modifier = Modifier.fillMaxWidth(),
            onClick = onLogin
        )
        if (log.isNotEmpty()) {
            Spacer(Modifier.height(16.dp))
            Box(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp))
                    .background(Color(0xFF140C07).copy(alpha = 0.75f))
                    .border(1.dp, NC.Paper.copy(alpha = 0.2f), RoundedCornerShape(6.dp))
                    .padding(10.dp)
            ) {
                Text(log.takeLast(4).joinToString("\n"), color = NC.Paper, fontSize = 12.sp)
            }
        }
    }
}

// ---------- Rak provider ----------
@Composable
private fun Shelf(
    provider: Provider,
    shelfFiles: List<CloudFile>,
    selected: Boolean,
    onClick: () -> Unit
) {
    val dim = !provider.connected
    Column(
        modifier = Modifier.fillMaxWidth()
            .alpha(if (dim) 0.55f else 1f)
            .clickable { onClick() }
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            // slab papan nama rak
            Row(
                modifier = Modifier.clip(RoundedCornerShape(5.dp))
                    .background(
                        Brush.verticalGradient(
                            if (selected) listOf(Color(0xFFC98D4E), NC.Wood)
                            else listOf(NC.Wood, NC.WoodDark)
                        )
                    )
                    .padding(horizontal = 10.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp)
            ) {
                Text(
                    providerName(provider).uppercase(),
                    color = NC.Label, fontSize = 11.sp,
                    fontWeight = FontWeight.Black, letterSpacing = 1.sp
                )
                Box(
                    Modifier.size(7.dp).clip(RoundedCornerShape(50))
                        .background(if (provider.connected) NC.Ok else NC.Off)
                )
                Text(
                    if (provider.connected) "online" else "belum terhubung",
                    color = if (provider.connected) NC.Ok else NC.Off,
                    fontSize = 11.sp, fontWeight = FontWeight.Bold
                )
            }
            if (selected) {
                Box(
                    Modifier.rotate(8f).clip(RoundedCornerShape(4.dp)).background(NC.Accent)
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                ) { Text("01", color = NC.DarkText, fontSize = 9.sp, fontWeight = FontWeight.Black) }
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(
            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp).padding(horizontal = 3.dp),
            horizontalArrangement = Arrangement.spacedBy(9.dp),
            verticalAlignment = Alignment.Bottom
        ) {
            if (shelfFiles.isEmpty()) {
                // kotak menunggu, jujur kosong
                Box(
                    modifier = Modifier.width(92.dp).height(56.dp)
                        .clip(RoundedCornerShape(4.dp))
                        .background(Brush.verticalGradient(listOf(NC.Karton, NC.KartonDark)))
                        .padding(7.dp)
                ) {
                    PaperLabel(if (provider.connected) "rak kosong" else "menunggu")
                }
            } else {
                shelfFiles.take(4).forEachIndexed { index, file ->
                    if (index % 3 == 2) {
                        // binder
                        Box(
                            modifier = Modifier.width(28.dp).height(72.dp)
                                .clip(RoundedCornerShape(3.dp))
                                .background(Color(0xFF38618C))
                                .padding(vertical = 6.dp),
                            contentAlignment = Alignment.TopCenter
                        ) {
                            Text(
                                file.name.take(10), color = Color.White, fontSize = 9.sp,
                                fontWeight = FontWeight.Bold, maxLines = 3,
                                overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center
                            )
                        }
                    } else {
                        // album berlabel kertas
                        Box(
                            modifier = Modifier.width(56.dp).height(70.dp)
                                .clip(RoundedCornerShape(topStart = 4.dp, topEnd = 8.dp, bottomEnd = 8.dp, bottomStart = 4.dp))
                                .background(
                                    Brush.linearGradient(
                                        if (index % 2 == 0)
                                            listOf(Color(0xFF7D3B34), Color(0xFF5D2A25))
                                        else
                                            listOf(Color(0xFF38618C), Color(0xFF274A6E))
                                    )
                                )
                                .padding(6.dp)
                        ) {
                            PaperLabel(file.name, 10)
                        }
                    }
                }
                if (shelfFiles.size > 4) {
                    PaperLabel("+${shelfFiles.size - 4} lagi")
                }
            }
        }
        // papan rak
        Box(
            Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(3.dp))
                .background(
                    Brush.verticalGradient(
                        if (selected) listOf(Color(0xFFC98D4E), NC.WoodDark)
                        else listOf(NC.Wood, NC.WoodDark)
                    )
                )
        )
        Spacer(Modifier.height(5.dp))
        Text(
            "${fmtSize(provider.usedBytes)} / ${fmtSize(provider.quotaBytes)} · ${shelfFiles.size} file",
            color = NC.Paper.copy(alpha = 0.85f), fontSize = 12.sp
        )
    }
}

// ---------- Sheet isi rak ----------
@Composable
private fun Sheet(
    view: String,
    selected: Provider?,
    files: List<CloudFile>,
    trashed: List<CloudFile>,
    query: String,
    onQuery: (String) -> Unit,
    searchFocus: FocusRequester,
    open: Boolean,
    onToggle: () -> Unit,
    loading: Boolean,
    loadError: String?,
    busy: Boolean,
    packDisabled: Boolean,
    packReason: String,
    onPack: () -> Unit,
    onRetry: () -> Unit,
    onDownload: (CloudFile) -> Unit,
    onTrash: (CloudFile) -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(topStart = 22.dp, topEnd = 22.dp))
            .background(NC.Window)
    ) {
        // pegangan sheet
        Box(
            modifier = Modifier.fillMaxWidth().clickable { onToggle() }
                .padding(top = 10.dp, bottom = 4.dp),
            contentAlignment = Alignment.Center
        ) {
            Box(Modifier.width(44.dp).height(5.dp).clip(RoundedCornerShape(50)).background(Color(0xFFB9C4C0)))
        }
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                when {
                    view == "trash" -> "Trash"
                    selected != null -> "${providerName(selected)} dibuka"
                    else -> "Rak"
                },
                color = NC.Ink, fontSize = 16.sp, fontWeight = FontWeight.Black
            )
            Spacer(Modifier.weight(1f))
            if (view == "rak" && selected != null) {
                Text(
                    "${fmtSize(selected.usedBytes)} / ${fmtSize(selected.quotaBytes)}",
                    color = NC.Ink.copy(alpha = 0.7f), fontSize = 12.sp
                )
            }
        }

        if (open) {
            if (view == "rak") {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedTextField(
                        value = query,
                        onValueChange = onQuery,
                        placeholder = { Text("Cari nama file") },
                        singleLine = true,
                        modifier = Modifier.weight(1f).focusRequester(searchFocus),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedTextColor = NC.Ink,
                            unfocusedTextColor = NC.Ink,
                            focusedContainerColor = Color(0xFFFFFDF4),
                            unfocusedContainerColor = Color(0xFFFFFDF4),
                            focusedBorderColor = NC.Wood,
                            unfocusedBorderColor = Color(0xFFD8C49A),
                            cursorColor = NC.WoodDark
                        )
                    )
                    PaperButton("Muat ulang", Glyph.MUAT, enabled = !busy, onClick = onRetry)
                }
                Spacer(Modifier.height(8.dp))
            }

            Box(modifier = Modifier.fillMaxWidth().heightIn(min = 150.dp, max = 320.dp)) {
                when {
                    loading && files.isEmpty() && view == "rak" -> SheetNote("Memuat rak...")
                    loadError != null && files.isEmpty() && view == "rak" -> Column(
                        modifier = Modifier.fillMaxWidth().padding(20.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Box(
                            Modifier.clip(RoundedCornerShape(4.dp))
                                .border(2.dp, NC.CapRed, RoundedCornerShape(4.dp))
                                .padding(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Text("Gagal memuat: $loadError", color = NC.CapRed, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        }
                        PaperButton("Coba lagi", Glyph.MUAT, onClick = onRetry)
                    }
                    view == "trash" -> Column(
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            "File yang kamu hapus masuk trash di server. Daftar trash server dan restore belum ada di API, yang tampil di sini hanya yang di-trash pada sesi ini.",
                            color = NC.Ink.copy(alpha = 0.75f), fontSize = 13.sp
                        )
                        if (trashed.isEmpty()) {
                            Text("Trash sesi ini kosong.", color = NC.Ink, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                        } else {
                            trashed.forEach { f ->
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    PaperLabel(f.name)
                                    Text(fmtSize(f.size), color = NC.Ink.copy(alpha = 0.7f), fontSize = 12.sp)
                                    Text(f.provider.uppercase(), color = NC.WoodDark, fontSize = 10.sp, fontWeight = FontWeight.Black)
                                }
                            }
                        }
                    }
                    selected == null -> SheetNote("Belum ada rak. Muat ulang untuk mengambil daftar rak dari server.")
                    !selected.connected -> SheetNote(
                        "${providerName(selected)} belum terhubung. Rak tampil redup karena memang belum aktif. Packing dinonaktifkan sampai akun terhubung."
                    )
                    else -> {
                        val shelfFiles = files.filter { fileOnShelf(it, selected) }
                            .filter { it.name.contains(query, ignoreCase = true) }
                        if (shelfFiles.isEmpty()) {
                            SheetNote(
                                if (query.isBlank()) "Rak ini kosong. Packing file pertama lewat tombol di bawah."
                                else "Tidak ada file cocok dengan \"$query\" di rak ini."
                            )
                        } else {
                            LazyVerticalGrid(
                                columns = GridCells.Fixed(3),
                                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 4.dp),
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                                verticalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                items(shelfFiles) { file ->
                                    FileCell(file, onDownload, onTrash)
                                }
                            }
                        }
                    }
                }
            }
        }

        // Packing selalu terjangkau jempol
        Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp)) {
            KartonButton(
                text = if (busy) "Packing berjalan..." else "+ PACKING FILE BARU",
                glyph = Glyph.PACK,
                enabled = !packDisabled,
                modifier = Modifier.fillMaxWidth(),
                onClick = onPack
            )
            if (packReason.isNotEmpty() && !busy) {
                Spacer(Modifier.height(6.dp))
                Text(packReason, color = NC.CapRed, fontSize = 12.sp, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun SheetNote(text: String) {
    Box(modifier = Modifier.fillMaxWidth().padding(22.dp), contentAlignment = Alignment.Center) {
        Text(text, color = NC.Ink.copy(alpha = 0.8f), fontSize = 14.sp, textAlign = TextAlign.Center)
    }
}

@Composable
private fun FileCell(file: CloudFile, onDownload: (CloudFile) -> Unit, onTrash: (CloudFile) -> Unit) {
    val ext = file.name.substringAfterLast('.', "").lowercase()
    val thumb = when (ext) {
        "jpg", "jpeg", "png", "gif", "webp", "heic" ->
            Brush.verticalGradient(listOf(Color(0xFFF7C873), Color(0xFF5D8A5A)))
        "mp4", "mov", "mkv", "webm" ->
            Brush.linearGradient(listOf(Color(0xFF223344), Color(0xFF5577AA)))
        "zip", "rar", "7z", "tar", "gz" ->
            Brush.linearGradient(listOf(NC.Karton, NC.WoodLight))
        else ->
            Brush.verticalGradient(listOf(Color.White, Color(0xFFD9E2DE)))
    }
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Box(
            Modifier.fillMaxWidth().height(50.dp).clip(RoundedCornerShape(7.dp))
                .background(thumb)
                .border(1.dp, Color.Black.copy(alpha = 0.12f), RoundedCornerShape(7.dp))
        )
        Spacer(Modifier.height(5.dp))
        Text(
            file.name, color = NC.Ink, fontSize = 11.sp, fontWeight = FontWeight.Bold,
            maxLines = 2, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center
        )
        Text(fmtSize(file.size), color = NC.Ink.copy(alpha = 0.65f), fontSize = 11.sp)
        Spacer(Modifier.height(3.dp))
        Box(
            Modifier.clip(RoundedCornerShape(3.dp)).background(NC.Label)
                .border(1.dp, Color(0xFFB08A5A), RoundedCornerShape(3.dp))
                .padding(horizontal = 6.dp, vertical = 1.dp)
        ) {
            Text(file.provider.uppercase(), color = NC.WoodDark, fontSize = 9.sp, fontWeight = FontWeight.Black)
        }
        Spacer(Modifier.height(7.dp))
        CapButton("Download", Glyph.DOWNLOAD, NC.CapGreen, -1.5f) { onDownload(file) }
        Spacer(Modifier.height(6.dp))
        CapButton("Trash", Glyph.TRASH, NC.CapRed, 1.5f) { onTrash(file) }
    }
}
